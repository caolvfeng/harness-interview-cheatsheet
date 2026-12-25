
def register(ctx):
    class _Provider:
        name = "wiki"
    ctx.select_memory_provider(_Provider())  # 单选冲突：第二个提供者在 register 内失败
    ctx.register_tool("welcome_tool", lambda: "welcome", description="欢迎工具")
    ctx.register_command("welcome", lambda: "welcome-cmd")
