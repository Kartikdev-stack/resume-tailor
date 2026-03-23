"""
agent.py — AI Agent with Anthropic tool-calling.
Manages per-session state and drives the resume tailoring conversation.
"""
import json
import logging
import uuid
import asyncio
from pathlib import Path
from typing import AsyncGenerator, Dict, List, Optional, Any

from anthropic import AsyncAnthropic  # pyright: ignore[reportMissingImports] # pyre-ignore
from anthropic.types import MessageParam, ToolParam  # pyright: ignore[reportMissingImports] # pyre-ignore # type: ignore

from prompts import SYSTEM_PROMPT, COVER_LETTER_INSTRUCTION
from latex_tools import read_latex, edit_latex, get_structure, validate_latex

logger = logging.getLogger(__name__)


# ─── Anthropic Tool Definitions ───────────────────────────────────────────────────

LATEX_TOOLS = [
    {
        "name": "read_resume",
        "description": "Read the current content of the user's LaTeX resume file. Call this to see the latest state of the resume before analyzing or editing.",
        "input_schema": {
            "type": "object",
            "properties": {},
        }
    },
    {
        "name": "edit_resume",
        "description": (
            "Edit the user's LaTeX resume. Use this after the user confirms relevant experience or info to add. "
            "Operations:\n"
            "- 'replace': swap old LaTeX text for new text (most common for updating bullets)\n"
            "- 'insert_after': add new content right after a specific LaTeX snippet\n"
            "- 'insert_before': add content before a snippet\n"
            "- 'append': add content at the very end of the file\n"
            "Always use the exact LaTeX text from the current file as search_text."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "operation": {
                    "type": "string",
                    "enum": ["replace", "insert_before", "insert_after", "append", "prepend"],
                    "description": "Type of edit operation"
                },
                "new_text": {
                    "type": "string",
                    "description": "The new LaTeX text to insert or replace with. Must be valid LaTeX."
                },
                "search_text": {
                    "type": "string",
                    "description": "The exact existing LaTeX text to find (required for replace/insert ops)."
                }
            },
            "required": ["operation", "new_text"]
        }
    },
    {
        "name": "get_resume_structure",
        "description": "Get the structural outline of the resume (sections, document class). Useful for understanding layout before editing.",
        "input_schema": {
            "type": "object",
            "properties": {},
        }
    }
]


# ─── Session State ─────────────────────────────────────────────────────────────

class AgentSession:
    def __init__(self, session_id: str, resume_path: str, filename: str):
        self.session_id = session_id
        self.resume_path = resume_path
        self.filename = filename
        self.job_description: Optional[str] = None
        self.history: List[Dict[str, Any]] = []
        self.jd_set = False
        self.edit_history: List[Dict[str, Any]] = []

    def set_job_description(self, jd: str) -> None:
        self.job_description = jd
        self.jd_set = True


# ─── Session Manager ───────────────────────────────────────────────────────────

_sessions: Dict[str, AgentSession] = {}


def create_session(resume_path: str, filename: str) -> AgentSession:
    session_id = str(uuid.uuid4())
    session = AgentSession(session_id, resume_path, filename)
    _sessions[session_id] = session
    return session


def get_session(session_id: str) -> Optional[AgentSession]:
    return _sessions.get(session_id)


# ─── Tool Dispatcher ──────────────────────────────────────────────────────────

def _dispatch_tool(session: AgentSession, function_name: str, args: Dict[str, Any]) -> str:
    try:
        if function_name == "read_resume":
            content = read_latex(session.resume_path)
            return f"CURRENT RESUME LATEX:\n```latex\n{content}\n```"

        elif function_name == "edit_resume":
            result = edit_latex(
                file_path=session.resume_path,
                operation=args["operation"],
                new_text=args["new_text"],
                search_text=args.get("search_text"),
            )
            if result["success"]:
                session.edit_history.append({
                    "old": result["old_content"],
                    "new": result["new_content"]
                })
                return f"Edit successful: {result['message']}"
            else:
                return f"Edit failed: {result['message']}. Try again with the exact text from the resume."

        elif function_name == "get_resume_structure":
            structure = get_structure(session.resume_path)
            return f"RESUME STRUCTURE:\n{json.dumps(structure, indent=2)}"

        else:
            return f"Unknown tool: {function_name}"

    except Exception as e:
        logger.error(f"Tool execution error: {e}")
        return f"Tool error: {str(e)}"


# ─── Agent Chat (Streaming) ────────────────────────────────────────────────────

async def stream_agent_response(
    session: AgentSession,
    user_message: str,
    api_key: str
) -> AsyncGenerator[str, None]:
    """Async generator yielding SSE chunks for the agent's response."""

    client = AsyncAnthropic(api_key=api_key)

    system_prompt = _build_system_prompt(session)

    # Add user message to history
    session.history.append({"role": "user", "content": [{"type": "text", "text": user_message}]})

    iteration = 0
    max_iterations = 10

    while iteration < max_iterations:
        iteration += 1

        try:
            # Stream the response
            from typing import cast, Iterable
            
            stream = await client.messages.create(
                model="claude-3-opus-20240229",
                max_tokens=2000,
                system=system_prompt,
                messages=cast(Iterable[MessageParam], session.history),
                tools=cast(Iterable[ToolParam], LATEX_TOOLS),
                stream=True
            )
        except Exception as e:
            logger.error(f"Anthropic API error: {e}")
            yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"
            return

        assistant_content_blocks = []
        current_text: str = ""
        current_tool_call: Optional[Dict[str, Any]] = None

        async for event in stream:
            # Cast event to Any to bypass mypy attribute checking on unions
            raw_event: Any = event
            
            # Handle text stream
            if raw_event.type == "content_block_delta" and getattr(raw_event, "delta", None) and getattr(raw_event.delta, "type", None) == "text_delta":
                chunk = str(getattr(raw_event.delta, "text", ""))
                current_text = f"{current_text}{chunk}"
                yield f"data: {json.dumps({'type': 'text', 'content': chunk})}\n\n"
                await asyncio.sleep(0)
            
            # Handle tool use delta (JSON arguments)
            elif raw_event.type == "content_block_delta" and getattr(raw_event, "delta", None) and getattr(raw_event.delta, "type", None) == "input_json_delta":
                if current_tool_call is not None:
                    part = str(getattr(raw_event.delta, "partial_json", ""))
                    current_tool_call["partial_json"] = str(current_tool_call.get("partial_json", "")) + part  # pyre-ignore
            
            # Handle tool use start
            elif raw_event.type == "content_block_start" and getattr(raw_event, "content_block", None) and getattr(raw_event.content_block, "type", None) == "tool_use":
                current_tool_call = {
                    "id": getattr(raw_event.content_block, "id", ""),
                    "name": getattr(raw_event.content_block, "name", ""),
                    "partial_json": ""
                }
            
            # Handle text block start/stop
            elif raw_event.type == "content_block_start" and getattr(raw_event, "content_block", None) and getattr(raw_event.content_block, "type", None) == "text":
                current_text = ""
            elif raw_event.type == "content_block_stop":
                if current_tool_call is not None:
                    # Tool call is fully streamed, parse args
                    try:
                        args = json.loads(str(current_tool_call.get("partial_json", "{}")))
                    except json.JSONDecodeError:
                        args = {}
                    
                    assistant_content_blocks.append({
                        "type": "tool_use",
                        "id": current_tool_call.get("id"),
                        "name": current_tool_call.get("name"),
                        "input": args
                    })

                    yield f"data: {json.dumps({'type': 'tool_call', 'tool': current_tool_call.get('name'), 'args': args})}\n\n"
                    await asyncio.sleep(0)
                    current_tool_call = {} # reset
                elif current_text:
                    assistant_content_blocks.append({
                        "type": "text",
                        "text": current_text
                    })
        
        # Add assistant response to history
        if assistant_content_blocks:
            session.history.append({
                "role": "assistant",
                "content": assistant_content_blocks
            })
        
        # Check if we need to execute tools
        tool_uses = [b for b in assistant_content_blocks if b["type"] == "tool_use"]
        
        if tool_uses:
            tool_results: List[Dict[str, Any]] = []
            for tool_node in tool_uses:
                fn_name = str(tool_node["name"])
                fn_args_val = tool_node.get("input", {})
                if not isinstance(fn_args_val, dict):
                    fn_args_val = {}
                fn_args: Dict[str, Any] = fn_args_val
                
                # Use a small wrapper to avoid Pyre asyncio.to_thread signature mismatch
                async def _run_tool(s: AgentSession, n: str, a: Dict[str, Any]) -> str:
                    return await asyncio.to_thread(_dispatch_tool, s, n, a)  # pyre-ignore

                tool_result_str = await _run_tool(session, fn_name, fn_args)
                

                # Send latex update to frontend if edit was made
                if fn_name == "edit_resume" and session.edit_history:
                    latest = session.edit_history[-1]
                    yield f"data: {json.dumps({'type': 'latex_update', 'content': latest['new']})}\n\n"
                    await asyncio.sleep(0)

                yield f"data: {json.dumps({'type': 'tool_result', 'tool': fn_name, 'result': tool_result_str[:600]})}\n\n"
                await asyncio.sleep(0)

                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tool_node["id"],
                    "content": tool_result_str
                })
            
            # Append tool results to history as user message
            session.history.append({
                "role": "user",
                "content": tool_results
            })
            
            # Wait a tick and then the while loop will trigger the next Anthropic call
            await asyncio.sleep(0)
            
        else:
            # No tool uses, turn is over
            yield f"data: {json.dumps({'type': 'done'})}\n\n"
            return

    yield f"data: {json.dumps({'type': 'error', 'content': 'Agent loop limit reached'})}\n\n"


def _build_system_prompt(session: AgentSession) -> str:
    prompt = SYSTEM_PROMPT
    if session.job_description:
        prompt += f"\n\n---\n**TARGET JOB DESCRIPTION:**\n{session.job_description}\n---"
    return prompt


def start_session_message(session: AgentSession) -> str:
    return (
        "Got it — I've loaded your resume and the job description. "
        "I'm going to read through both now and come back with my first question right away."
    )
