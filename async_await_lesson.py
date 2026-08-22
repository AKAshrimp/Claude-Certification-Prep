"""
async_await_lesson.py

一个可以直接运行的 async / await 教学脚本。

运行：
    python async_await_lesson.py

这个脚本不会调用真实 API，而是用 asyncio.sleep() 模拟网络等待。
这样你可以安全、免费地观察同步和异步执行的差异。
"""

import asyncio
import sys
import time


# Windows PowerShell/VS Code may default to a legacy code page such as cp950.
# Force UTF-8 so the Chinese teaching text prints correctly.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")


def title(text: str) -> None:
    """Print a readable section title."""
    print("\n" + "=" * 70)
    print(text)
    print("=" * 70)


def elapsed(start: float) -> str:
    """Return elapsed time in seconds."""
    return f"{time.perf_counter() - start:.2f} 秒"


# ---------------------------------------------------------------------------
# 1. A synchronous task
# ---------------------------------------------------------------------------

def fake_api_call_sync(name: str, seconds: float = 1.0) -> str:
    """同步任务：程序会在 time.sleep() 期间完全等待。"""
    print(f"[同步] {name} 开始")
    time.sleep(seconds)
    print(f"[同步] {name} 完成")
    return f"{name} 的结果"


def run_sync_example() -> None:
    title("1. 同步执行：一个任务完成后，才开始下一个")
    start = time.perf_counter()

    results = [
        fake_api_call_sync("API 请求 A"),
        fake_api_call_sync("API 请求 B"),
        fake_api_call_sync("API 请求 C"),
    ]

    print(f"结果：{results}")
    print(f"总耗时：{elapsed(start)}")
    print("优点：简单、容易理解、适合有先后依赖的任务。")
    print("缺点：等待网络/API 时，程序无法做其他工作。")


# ---------------------------------------------------------------------------
# 2. Async tasks run one after another
# ---------------------------------------------------------------------------

async def fake_api_call_async(name: str, seconds: float = 1.0) -> str:
    """异步任务：await 等待时，事件循环可以运行其他异步任务。"""
    print(f"[异步] {name} 开始")
    await asyncio.sleep(seconds)
    print(f"[异步] {name} 完成")
    return f"{name} 的结果"


async def run_async_sequential_example() -> None:
    title("2. 异步但顺序执行：仍然一个接一个")
    start = time.perf_counter()

    # 这里虽然使用 async，但每次都 await 完成后才继续。
    result_a = await fake_api_call_async("API 请求 A")
    result_b = await fake_api_call_async("API 请求 B")
    result_c = await fake_api_call_async("API 请求 C")

    print(f"结果：{[result_a, result_b, result_c]}")
    print(f"总耗时：{elapsed(start)}")
    print("重点：async alone 不会自动并发；写法仍然决定执行顺序。")


# ---------------------------------------------------------------------------
# 3. Async tasks running concurrently
# ---------------------------------------------------------------------------

async def run_async_concurrent_example() -> None:
    title("3. 异步并发：同时等待多个 API 请求")
    start = time.perf_counter()

    results = await asyncio.gather(
        fake_api_call_async("API 请求 A"),
        fake_api_call_async("API 请求 B"),
        fake_api_call_async("API 请求 C"),
    )

    print(f"结果：{list(results)}")
    print(f"总耗时：{elapsed(start)}")
    print("优点：三个独立的网络等待可以重叠，通常更快。")
    print("注意：这不是 CPU 多线程；它特别适合 API、数据库、文件等等待任务。")


# ---------------------------------------------------------------------------
# 4. Why await matters
# ---------------------------------------------------------------------------

async def await_explanation() -> None:
    title("4. await 的作用")
    print("await 的意思是：等待这个异步操作，但允许其他异步任务运行。")
    print("如果忘记 await，你拿到的可能只是 coroutine，而不是实际结果。")

    # 正确：
    result = await fake_api_call_async("正确的调用", seconds=0.2)
    print(f"正确结果：{result}")

    # 错误示例放在注释中，避免脚本真的产生警告：
    #
    # result = fake_api_call_async("忘记 await")
    # print(result)  # 这不是 API 结果，而是 coroutine 对象


# ---------------------------------------------------------------------------
# 5. LangGraph / LangChain mental model
# ---------------------------------------------------------------------------

async def fake_model_ainvoke(message: str) -> str:
    """模拟 LangChain 的 model.ainvoke()。"""
    print(f"[模型] 收到：{message}")
    await asyncio.sleep(0.5)
    return "这是模型的回答"


def fake_model_invoke(message: str) -> str:
    """模拟 LangChain 的 model.invoke()。"""
    print(f"[模型] 收到：{message}")
    time.sleep(0.5)
    return "这是模型的回答"


async def run_langgraph_comparison() -> None:
    title("5. LangGraph 中的 invoke 和 ainvoke")

    print("同步节点通常写成：")
    print('    response = model.invoke(messages)')
    print("异步节点通常写成：")
    print('    response = await model.ainvoke(messages)')

    print("\n模拟同步调用：")
    print(fake_model_invoke("解释什么是工具调用"))

    print("\n模拟异步调用：")
    print(await fake_model_ainvoke("解释什么是工具调用"))

    print("\nLangGraph agent 的常见循环：")
    print("用户输入 → 模型节点 → 是否需要工具？")
    print("                         ├─ 否 → 最终答案")
    print("                         └─ 是 → 工具节点 → 模型节点")


async def main() -> None:
    run_sync_example()
    await run_async_sequential_example()
    await run_async_concurrent_example()
    await await_explanation()
    await run_langgraph_comparison()

    title("最终记忆卡片")
    print("async def  = 定义异步函数")
    print("await      = 等待异步操作完成")
    print("asyncio.run = 启动异步程序")
    print("gather     = 并发运行多个异步任务")
    print("invoke     = 同步调用模型")
    print("ainvoke    = 异步调用模型")
    print("\n什么时候使用异步？")
    print("当任务主要在等待 API、数据库或网络响应时，异步通常可以提高吞吐量。")
    print("如果任务有严格先后依赖，或者代码很简单，同步通常更容易维护。")


if __name__ == "__main__":
    asyncio.run(main())
