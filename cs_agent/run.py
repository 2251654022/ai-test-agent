"""启动入口"""
import sys
import os

os.chdir(os.path.dirname(__file__))

if __name__ == "__main__":
    mock_mode = "--mock" in sys.argv
    if mock_mode:
        os.environ["LLM_PROVIDER"] = "mock"

    print("=" * 60)
    print("  智能客服质检与知识库自进化 Agent 系统")
    print(f"  LLM模式: {os.getenv('LLM_PROVIDER', 'mock')}")
    print("  启动地址: http://localhost:8000")
    print("=" * 60)

    # 初始化数据库和演示数据
    from seed_data import seed_database
    seed_database()

    # 启动调度器（BackgroundScheduler 自带后台线程）
    from scheduler import start_scheduler
    start_scheduler()

    # 启动 Flask
    from web_app import app
    app.run(host="0.0.0.0", port=8000, debug=False)
