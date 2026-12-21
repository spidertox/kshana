// kshana-wasm.js — minimal WASI preview1 shim that runs the real
// KSHANA compiler (kshana.wasm, built by scripts/build_wasm.py)
// in a browser tab or under node. In-memory files only: the
// compiler's check/fmt/emit-c/lsp commands work fully; run/build
// need a C compiler subprocess, which WASI cannot provide, and
// sockets/dlopen/try-catch degrade to error-as-value (see the
// __wasi__ guards in the runtime).
//
// Usage:
//   const r = await runKshanaWasm(wasmBytes, ["check", "main.ksh"],
//                                 { "main.ksh": code });
//   r = { code, stdout, stderr, files }  // files: written outputs
(function (global) {
  "use strict";
  const ERRNO = { SUCCESS: 0, BADF: 8, EXIST: 20, INVAL: 28, IO: 29,
                  ISDIR: 31, NOENT: 44, NOTDIR: 54, NOTSUP: 58 };
  const FT = { CHAR: 2, DIR: 3, REG: 4 };

  async function runKshanaWasm(wasmBytes, args, filesIn) {
    const enc = new TextEncoder(), dec = new TextDecoder();
    const files = new Map();
    for (const [name, content] of Object.entries(filesIn || {}))
      files.set(name, typeof content === "string" ? enc.encode(content)
                                                   : new Uint8Array(content));
    const argv = ["kshana", ...(args || [])].map((a) => enc.encode(a));
    const env = [enc.encode("KSHANA_WASM=1")];
    let stdout = "", stderr = "";
    const fds = new Map([
      [0, { type: FT.CHAR, pos: 0, data: new Uint8Array(0) }],
      [1, { type: FT.CHAR, pos: 0 }],
      [2, { type: FT.CHAR, pos: 0 }],
      [3, { type: FT.DIR, pos: 0, path: "." }],
    ]);
    let nextFd = 4;
    let memory = null;
    const u8 = () => new Uint8Array(memory.buffer);
    const dv = () => new DataView(memory.buffer);
    const writeStr = (ptr, bytes) => u8().set(bytes, ptr);

    function sizes(list, countPtr, sizePtr) {
      dv().setUint32(countPtr, list.length, true);
      dv().setUint32(sizePtr,
                     list.reduce((n, b) => n + b.length + 1, 0), true);
      return ERRNO.SUCCESS;
    }
    function getList(list, ptrsPtr, bufPtr) {
      let p = bufPtr;
      list.forEach((b, i) => {
        dv().setUint32(ptrsPtr + i * 4, p, true);
        writeStr(p, b);
        u8()[p + b.length] = 0;
        p += b.length + 1;
      });
      return ERRNO.SUCCESS;
    }
    function iovs(ptr, count) {
      const out = [];
      for (let i = 0; i < count; i++)
        out.push([dv().getUint32(ptr + i * 8, true),
                  dv().getUint32(ptr + i * 8 + 4, true)]);
      return out;
    }
    function filestat(ptr, type, size) {
      const v = dv();
      for (let i = 0; i < 64; i += 8) v.setBigUint64(ptr + i, 0n, true);
      u8()[ptr + 16] = type;
      v.setBigUint64(ptr + 24, 1n, true);          // nlink
      v.setBigUint64(ptr + 32, BigInt(size), true);
    }
    const clean = (p) => p.replace(/^\.\//, "");

    const wasi = {
      args_sizes_get: (c, s) => sizes(argv, c, s),
      args_get: (p, b) => getList(argv, p, b),
      environ_sizes_get: (c, s) => sizes(env, c, s),
      environ_get: (p, b) => getList(env, p, b),
      clock_time_get: (id, _precision, result) => {
        const ns = id === 0 ? BigInt(Date.now()) * 1000000n
                            : BigInt(Math.round(performance.now() * 1e6));
        dv().setBigUint64(result, ns, true);
        return ERRNO.SUCCESS;
      },
      fd_fdstat_get: (fd, ptr) => {
        const f = fds.get(fd);
        if (!f) return ERRNO.BADF;
        u8()[ptr] = f.type;
        dv().setUint16(ptr + 2, 0, true);
        dv().setBigUint64(ptr + 8, 0xffffffffffffffffn, true);
        dv().setBigUint64(ptr + 16, 0xffffffffffffffffn, true);
        return ERRNO.SUCCESS;
      },
      fd_fdstat_set_flags: () => ERRNO.SUCCESS,
      fd_prestat_get: (fd, ptr) => {
        if (fd !== 3) return ERRNO.BADF;
        u8()[ptr] = 0;
        dv().setUint32(ptr + 4, 1, true);          // "." length
        return ERRNO.SUCCESS;
      },
      fd_prestat_dir_name: (fd, ptr, len) => {
        if (fd !== 3) return ERRNO.BADF;
        writeStr(ptr, enc.encode(".".slice(0, len)));
        return ERRNO.SUCCESS;
      },
      fd_read: (fd, iovsPtr, count, nreadPtr) => {
        const f = fds.get(fd);
        if (!f || f.type === FT.DIR) return ERRNO.BADF;
        const data = f.path ? files.get(f.path) : f.data;
        let n = 0;
        for (const [ptr, len] of iovs(iovsPtr, count)) {
          const chunk = data.subarray(f.pos, f.pos + len);
          writeStr(ptr, chunk);
          f.pos += chunk.length;
          n += chunk.length;
          if (chunk.length < len) break;
        }
        dv().setUint32(nreadPtr, n, true);
        return ERRNO.SUCCESS;
      },
      fd_write: (fd, iovsPtr, count, nwrittenPtr) => {
        const f = fds.get(fd);
        if (!f || f.type === FT.DIR) return ERRNO.BADF;
        let n = 0;
        for (const [ptr, len] of iovs(iovsPtr, count)) {
          const chunk = u8().subarray(ptr, ptr + len);
          if (fd === 1) stdout += dec.decode(chunk, { stream: true });
          else if (fd === 2) stderr += dec.decode(chunk, { stream: true });
          else if (f.path) {
            let data = files.get(f.path);
            const need = f.pos + len;
            if (need > data.length) {
              const grown = new Uint8Array(need);
              grown.set(data);
              data = grown;
              files.set(f.path, data);
            }
            data.set(chunk, f.pos);
            f.pos += len;
          }
          n += len;
        }
        dv().setUint32(nwrittenPtr, n, true);
        return ERRNO.SUCCESS;
      },
      fd_seek: (fd, offset, whence, result) => {
        const f = fds.get(fd);
        if (!f) return ERRNO.BADF;
        const size = f.path ? files.get(f.path).length
                            : (f.data ? f.data.length : 0);
        const base = whence === 0 ? 0 : whence === 1 ? f.pos : size;
        f.pos = Math.max(0, base + Number(offset));
        dv().setBigUint64(result, BigInt(f.pos), true);
        return ERRNO.SUCCESS;
      },
      fd_readdir: (fd, _buf, _len, _cookie, nreadPtr) => {
        if (!fds.has(fd)) return ERRNO.BADF;
        dv().setUint32(nreadPtr, 0, true);
        return ERRNO.SUCCESS;
      },
      fd_close: (fd) => (fds.delete(fd) ? ERRNO.SUCCESS : ERRNO.BADF),
      path_open: (_dirfd, _dirflags, pathPtr, pathLen, oflags,
                  _rb, _ri, _fdflags, resultFd) => {
        const path = clean(dec.decode(u8().subarray(pathPtr,
                                                    pathPtr + pathLen)));
        if (path === "." || path === "") {
          const fd = nextFd++;
          fds.set(fd, { type: FT.DIR, pos: 0, path: "." });
          dv().setUint32(resultFd, fd, true);
          return ERRNO.SUCCESS;
        }
        if (!files.has(path)) {
          if (!(oflags & 1)) return ERRNO.NOENT;   // no O_CREAT
          files.set(path, new Uint8Array(0));
        } else if (oflags & 8) {                   // O_TRUNC
          files.set(path, new Uint8Array(0));
        }
        const fd = nextFd++;
        fds.set(fd, { type: FT.REG, pos: 0, path });
        dv().setUint32(resultFd, fd, true);
        return ERRNO.SUCCESS;
      },
      path_filestat_get: (_fd, _flags, pathPtr, pathLen, ptr) => {
        const path = clean(dec.decode(u8().subarray(pathPtr,
                                                    pathPtr + pathLen)));
        if (path === "." || path === "") {
          filestat(ptr, FT.DIR, 0);
          return ERRNO.SUCCESS;
        }
        if (!files.has(path)) return ERRNO.NOENT;
        filestat(ptr, FT.REG, files.get(path).length);
        return ERRNO.SUCCESS;
      },
      path_create_directory: () => ERRNO.SUCCESS,
      path_remove_directory: () => ERRNO.SUCCESS,
      path_unlink_file: (_fd, pathPtr, pathLen) => {
        const path = clean(dec.decode(u8().subarray(pathPtr,
                                                    pathPtr + pathLen)));
        return files.delete(path) ? ERRNO.SUCCESS : ERRNO.NOENT;
      },
      // v8.52: cli uses apth()/realpath for package symlink
      // containment; in-memory FS has no symlinks, so readlink
      // is NOENT and apth falls back to the lexical path.
      // v8.52: cli temp names use csprnghex -> getentropy ->
      // random_get; fill from WebCrypto (node + browser).
      random_get: (ptr, len) => {
        const buf = u8().subarray(ptr, ptr + len);
        for (let i = 0; i < buf.length; i += 65536)
          crypto.getRandomValues(buf.subarray(i, i + 65536));
        return ERRNO.SUCCESS;
      },
      path_readlink: () => ERRNO.NOENT,
      path_symlink: () => ERRNO.NOTSUP,
      proc_exit: (code) => { throw { __kshanaExit: code }; },
    };

    let code = 0;
    try {
      const { instance } = await WebAssembly.instantiate(wasmBytes, {
        wasi_snapshot_preview1: wasi,
      });
      memory = instance.exports.memory;
      instance.exports._start();
    } catch (e) {
      if (e && e.__kshanaExit !== undefined) code = e.__kshanaExit;
      else throw e;
    }
    const outFiles = {};
    for (const [name, data] of files) outFiles[name] = dec.decode(data);
    return { code, stdout, stderr, files: outFiles };
  }

  global.runKshanaWasm = runKshanaWasm;
  if (typeof module !== "undefined" && module.exports)
    module.exports = { runKshanaWasm };
})(typeof window !== "undefined" ? window : globalThis);
