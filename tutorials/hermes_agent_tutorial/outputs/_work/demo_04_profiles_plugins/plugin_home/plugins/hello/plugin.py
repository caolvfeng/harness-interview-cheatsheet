
def register(ctx):
    ctx.register_tool("hello_tool", lambda who="": f"OK:{who}", description="问候工具",
                      parameters={"type": "object", "properties": {"who": {"type": "string"}}})
    ctx.register_hook("pre_tool_call", lambda payload: None)
    ctx.register_command("hello", lambda: "hello-cmd", description="打招呼命令")
    class _Provider:
        name = "notes"
    ctx.select_memory_provider(_Provider())
