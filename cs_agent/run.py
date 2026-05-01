"""启动入口"""
import sys
import os

# 确保在正确的目录
os.chdir(os.path.dirname(__file__))

if __name__ == "__main__":
    import uvicorn
    from web_app import app
    from seed_data import seed_database

    mock_mode = "--mock" in sys.argv
    if mock_mode:
        os.environ["LLM_PROVIDER"] = "mock"

    print("=" * 60)
    print("  智能客服质检与知识库自进化 Agent 系统")
    print(f"  LLM模式: {os.getenv('LLM_PROVIDER', 'mock')}")
    print("  启动地址: http://localhost:8000")
    print("=" * 60)

    seed_database()

    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
