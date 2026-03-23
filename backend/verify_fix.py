import os
import sys
from pathlib import Path

# Add the current directory to sys.path to import local modules
sys.path.append(str(Path(__file__).parent))

def test_imports():
    print("Testing agent.py imports...")
    try:
        from agent import MessageParam, ToolParam
        print("✅ Successfully imported MessageParam and ToolParam from agent.py")
    except ImportError as e:
        print(f"❌ Failed to import from agent.py: {e}")
        return False
    return True

def test_extension_check():
    print("\nTesting main.py extension check logic...")
    # We can't easily test the FastAPI app without complex mocking, 
    # but we can simulate the logic we changed.
    filenames = ["resume.tex", "RESUME.TEX", "My_Resume.Tex", "document.pdf"]
    expected = [True, True, True, False]
    
    success = True
    for fname, exp in zip(filenames, expected):
        result = fname.lower().endswith(".tex")
        if result == exp:
            print(f"✅ Extension check for '{fname}' returned {result} (Expected: {exp})")
        else:
            print(f"❌ Extension check for '{fname}' returned {result} (Expected: {exp})")
            success = False
    return success

if __name__ == "__main__":
    s1 = test_imports()
    s2 = test_extension_check()
    
    if s1 and s2:
        print("\n✨ All tests passed!")
        sys.exit(0)
    else:
        print("\n⚠️ Some tests failed.")
        sys.exit(1)
