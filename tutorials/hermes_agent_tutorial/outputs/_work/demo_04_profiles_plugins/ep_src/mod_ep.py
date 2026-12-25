
def register(ctx):
    ctx.register_tool("ep_tool", lambda: "ep-ok", description="entry_point 工具")
