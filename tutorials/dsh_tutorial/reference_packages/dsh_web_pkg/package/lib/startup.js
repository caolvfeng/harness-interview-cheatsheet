import { parseCmdline } from "@deepseek-ai/dsh-cmdline";
import { Command } from "commander";
//#region lib/types/startup.js
/**
* The web app's command-line provider: it parses the `dsh --profile web` flag
* family (`--host`, `--port`, `--dev`, `--trusted-host`) and its `--help`
* text, then provides the immutable values as {@link WEB_STARTUP_SERVICE}.
* Ordinary rows inject that service before reading it from lazy config.
* @module @deepseek-ai/dsh-web-app/startup
*/
/** Stable Cordis plugin name. */
const name = "web-startup";
/** Services required before the flags can be resolved. */
const inject = ["cmdlineArgs"];
/** Service provided by this ordinary plugin and injected by flag-configured rows. */
const WEB_STARTUP_SERVICE = "webStartup";
/**
* This app's command: its flags, its description, and its help text.
* @returns a fresh program, so one process can parse more than once (tests).
*/
function webCommand() {
	return new Command().name("dsh --profile web").description("Serve the DeepSeek Harness browser UI.").helpOption("-h, --help", "show this help").option("--host <host>", "bind host; pass 0.0.0.0 to reach it from another machine").option("--port <port>", "listen port; pass 0 to let the OS pick a free one").option("--dev", "mount the client-plugin HMR receiver (run pnpm run dev:web separately to rebuild bundles)").option("--trusted-host <authority...>", "extra authority the /api browser-trust fence accepts (host or host:port; repeatable)").addHelpText("after", `
Examples:
  dsh --profile web                          serve on the composed host and port
  dsh --profile web --port 8080              serve on another port
  dsh --profile web --host 0.0.0.0           reach it from another machine on the LAN
  dsh --profile web --dev                    mount the client-plugin HMR receiver
`);
}
/**
* Turn the parsed flags into the value injected rows read.
* @param program - the parsed web command.
* @returns this invocation's immutable Web options.
*/
function planWebStartup(program) {
	const options = program.opts();
	if (options.port !== void 0 && !/^\d+$/.test(options.port)) program.error(`error: --port must be a number, got ${JSON.stringify(options.port)}`);
	return {
		...options.host !== void 0 && { host: options.host },
		...options.port !== void 0 && { port: Number(options.port) },
		mode: options.dev === true ? "development" : "production",
		trustedHosts: options.trustedHost ?? []
	};
}
/**
* Parse and provide the Web invocation as an ordinary Cordis service.
* @param ctx - plugin context carrying the command line.
* @returns nothing once values are provided, or when the command requested exit.
*/
function apply(ctx) {
	const values = parseCmdline(ctx, webCommand(), planWebStartup);
	if (values !== void 0) ctx.provide(WEB_STARTUP_SERVICE, values);
}
//#endregion
export { WEB_STARTUP_SERVICE, apply, inject, name };
