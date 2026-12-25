/**
 * Transport 抽象（教学增强）：官方 PI 的 RPC 把读写绑死在 stdin/stdout 上，
 * 这里把“一行进、一行出”抽成接口，让同一套协议跑在三种传输上：
 *   - stdio：本机子进程管道（忠实复刻官方形态）
 *   - unix / pipe：POSIX domain socket、Windows 命名管道（\\.\pipe\...）
 *   - tcp：127.0.0.1 回环端口（兜底，任何平台可用）
 */

import * as fs from 'node:fs/promises';
import net from 'node:net';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import type { Readable, Writable } from 'node:stream';
import { attachJsonlLineReader } from './jsonl.ts';

export interface Transport {
  /** 发送一整行（必须已带换行符）。 */
  send(line: string): void;
  /** 注册“收到一行”的回调（可能多次调用，都生效）。 */
  onLine(handler: (line: string) => void): void;
  /** 注册“连接关闭”的回调。 */
  onClose(handler: () => void): void;
  close(): void;
}

export type SocketAddress =
  | { kind: 'pipe'; name: string }
  | { kind: 'unix'; path: string }
  | { kind: 'tcp'; host: string; port: number };

let counter = 0;

/** 生成一个本机可用的默认地址：Windows 用命名管道，其余平台用 Unix domain socket。 */
export function defaultAddress(prefix = 'pi-rpc'): SocketAddress {
  const id = `${prefix}-${process.pid}-${(counter++).toString(36)}`;
  if (process.platform === 'win32') {
    return { kind: 'pipe', name: `\\\\.\\pipe\\${id}` };
  }
  return { kind: 'unix', path: join(tmpdir(), `${id}.sock`) };
}

export function addressToString(address: SocketAddress): string {
  if (address.kind === 'tcp') return `tcp://${address.host}:${address.port}`;
  return address.kind === 'pipe' ? address.name : address.path;
}

function listenArgs(address: SocketAddress): [string | number, string | number | undefined] {
  if (address.kind === 'tcp') return [address.port, address.host];
  return [address.kind === 'pipe' ? address.name : address.path, undefined];
}

function connectArgs(address: SocketAddress): [number, string] | [string] {
  if (address.kind === 'tcp') return [address.port, address.host];
  return [address.kind === 'pipe' ? address.name : address.path];
}

/** 把“可读流 + 可写流”包装成 Transport（stdio 或任意管道）。 */
export function streamTransport(readable: Readable, writable: Writable): Transport {
  const lineHandlers: Array<(line: string) => void> = [];
  const closeHandlers: Array<() => void> = [];
  const detach = attachJsonlLineReader(readable, (line) => {
    for (const handler of [...lineHandlers]) handler(line);
  });
  // 关闭通知只触发一次：无论是对端关闭（end）还是本端主动 close()
  let closed = false;
  const notifyClose = () => {
    if (closed) return;
    closed = true;
    for (const handler of [...closeHandlers]) handler();
  };
  readable.once('end', notifyClose);

  return {
    send: (line) => {
      writable.write(line);
    },
    onLine: (handler) => {
      lineHandlers.push(handler);
    },
    onClose: (handler) => {
      closeHandlers.push(handler);
    },
    close: () => {
      detach();
      readable.off('end', notifyClose);
      writable.end();
      notifyClose();
    },
  };
}

/** 把一个 TCP 连接（或命名管道连接）包装成 Transport。 */
export function socketTransport(socket: net.Socket): Transport {
  const lineHandlers: Array<(line: string) => void> = [];
  const closeHandlers: Array<() => void> = [];
  const detach = attachJsonlLineReader(socket, (line) => {
    for (const handler of [...lineHandlers]) handler(line);
  });
  socket.on('close', () => {
    detach();
    for (const handler of [...closeHandlers]) handler();
  });
  // 必须挂 error 监听，否则对端异常断开会导致本进程未捕获异常
  socket.on('error', () => {});

  return {
    send: (line) => {
      if (!socket.destroyed) socket.write(line);
    },
    onLine: (handler) => {
      lineHandlers.push(handler);
    },
    onClose: (handler) => {
      closeHandlers.push(handler);
    },
    close: () => {
      detach();
      socket.destroy();
    },
  };
}

export interface SocketServerHandle {
  address: SocketAddress;
  close(): Promise<void>;
}

/** 监听一个本机 Socket 地址，每来一个连接就产出一个 Transport。 */
export async function listenSocket(
  address: SocketAddress,
  onConnection: (transport: Transport) => void,
): Promise<SocketServerHandle> {
  const server = net.createServer((socket) => {
    onConnection(socketTransport(socket));
  });
  await new Promise<void>((resolve, reject) => {
    server.once('error', reject);
    const [portOrPath, host] = listenArgs(address);
    if (typeof portOrPath === 'string') {
      server.listen(portOrPath, () => resolve());
    } else {
      server.listen(portOrPath, host as string, () => resolve());
    }
  });

  let actual = address;
  if (address.kind === 'tcp') {
    const info = server.address();
    if (info && typeof info === 'object') actual = { kind: 'tcp', host: address.host, port: info.port };
  }

  return {
    address: actual,
    close: async () => {
      await new Promise<void>((resolve) => server.close(() => resolve()));
      if (actual.kind === 'unix') {
        await fs.unlink(actual.path).catch(() => {});
      }
    },
  };
}

/** 连接到 Socket 服务端，得到 Transport。 */
export async function connectSocket(address: SocketAddress): Promise<Transport> {
  const socket = await new Promise<net.Socket>((resolve, reject) => {
    const args = connectArgs(address);
    const s = args.length === 2 ? net.connect(args[0], args[1]) : net.connect(args[0]);
    const onError = (error: Error) => {
      s.off('connect', onConnect);
      reject(error);
    };
    const onConnect = () => {
      s.off('error', onError);
      resolve(s);
    };
    s.once('error', onError);
    s.once('connect', onConnect);
  });
  return socketTransport(socket);
}