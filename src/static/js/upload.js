// Large uploads in pieces (ADR-0160): the file goes in pieces of 8 MiB, with progress, retries and going on after a
// break (also after reloading the page: the browser remembers the upload by the file). For a card of a CPAP device
// the person can choose its folder instead; the script then packs it as a ZIP without compression and can leave
// out the large recordings (the files are read lazily, never all at once). Without JavaScript the form uploads the
// file in one request as before.
(function () {
  "use strict";
  var form = document.querySelector("form[data-pieces]");
  if (!form) return;
  var base = form.getAttribute("data-pieces");
  var fileInput = form.querySelector("input[type=file][name=archive]");
  var folderInput = form.querySelector("[data-folder-input]");
  var skipBox = form.querySelector("[data-skip]");
  var box = document.querySelector("[data-upload-progress]");
  var bar = box.querySelector("progress");
  var text = box.querySelector("[data-upload-text]");
  var stop = box.querySelector("[data-upload-cancel]");
  var t = JSON.parse(document.getElementById("upload-words").textContent);
  var csrf = form.querySelector("input[name=csrfmiddlewaretoken]").value;
  var busy = false, cancelled = false, current = null;

  if (folderInput) folderInput.closest("[data-folder]").hidden = false;
  if (fileInput && folderInput) {
    fileInput.addEventListener("change", function () { if (fileInput.files.length) folderInput.value = ""; });
    folderInput.addEventListener("change", function () {
      if (folderInput.files.length) { fileInput.value = ""; fileInput.required = false; }
    });
  }

  function say(message) { text.textContent = message; }
  function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
  function mb(bytes) { return (bytes / 1048576).toLocaleString(undefined, {maximumFractionDigits: 0}); }

  // --- ZIP without compression, built lazily from the chosen files ---------------------------------------------
  var table = null;
  function crcTable() {
    if (table) return table;
    table = new Uint32Array(256);
    for (var n = 0; n < 256; n++) {
      var c = n;
      for (var k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1;
      table[n] = c >>> 0;
    }
    return table;
  }
  async function crc32(file, done) {
    var tab = crcTable(), crc = 0xFFFFFFFF, reader = file.stream().getReader();
    for (;;) {
      var part = await reader.read();
      if (part.done) break;
      var bytes = part.value;
      for (var i = 0; i < bytes.length; i++) crc = tab[(crc ^ bytes[i]) & 0xFF] ^ (crc >>> 8);
      done(bytes.length);
    }
    return (crc ^ 0xFFFFFFFF) >>> 0;
  }
  function dosTime(ms) {
    var d = new Date(ms);
    return {time: (d.getHours() << 11) | (d.getMinutes() << 5) | (d.getSeconds() >> 1),
            date: ((Math.max(d.getFullYear(), 1980) - 1980) << 9) | ((d.getMonth() + 1) << 5) | d.getDate()};
  }
  async function zipFolder(files) {
    var encoder = new TextEncoder(), parts = [], central = [], offset = 0, total = 0, read = 0;
    files.forEach(function (f) { total += f.file.size; });
    if (files.length > 65000 || total > 4 * 1024 * 1024 * 1024 - 65536 * 200) throw new Error(t.too_large);
    for (var i = 0; i < files.length; i++) {
      if (cancelled) throw new Error(t.cancelled);
      var f = files[i], name = encoder.encode(f.path), stamp = dosTime(f.file.lastModified);
      var crc = await crc32(f.file, function (n) {
        read += n;
        bar.value = read / Math.max(total, 1);
        say(t.preparing.replace("%(done)s", mb(read)).replace("%(total)s", mb(total)));
      });
      var head = new DataView(new ArrayBuffer(30));
      head.setUint32(0, 0x04034b50, true); head.setUint16(4, 20, true); head.setUint16(6, 0x0800, true);
      head.setUint16(8, 0, true); head.setUint16(10, stamp.time, true); head.setUint16(12, stamp.date, true);
      head.setUint32(14, crc, true); head.setUint32(18, f.file.size, true); head.setUint32(22, f.file.size, true);
      head.setUint16(26, name.length, true); head.setUint16(28, 0, true);
      parts.push(head.buffer, name, f.file);
      var entry = new DataView(new ArrayBuffer(46));
      entry.setUint32(0, 0x02014b50, true); entry.setUint16(4, 20, true); entry.setUint16(6, 20, true);
      entry.setUint16(8, 0x0800, true); entry.setUint16(10, 0, true); entry.setUint16(12, stamp.time, true);
      entry.setUint16(14, stamp.date, true); entry.setUint32(16, crc, true); entry.setUint32(20, f.file.size, true);
      entry.setUint32(24, f.file.size, true); entry.setUint16(28, name.length, true);
      entry.setUint32(42, offset, true);
      central.push(entry.buffer, name);
      offset += 30 + name.length + f.file.size;
    }
    var size = 0;
    central.forEach(function (c) { size += c.byteLength; });
    var end = new DataView(new ArrayBuffer(22));
    end.setUint32(0, 0x06054b50, true); end.setUint16(8, files.length, true); end.setUint16(10, files.length, true);
    end.setUint32(12, size, true); end.setUint32(16, offset, true);
    return new Blob(parts.concat(central, [end.buffer]), {type: "application/zip"});
  }
  // What kindly has already (request, 2026-12-13: a file of the same path, size and SHA-256 is not sent again; one
  // that differs (changed on the card, or broken on the way before) goes again.
  async function onlyNew(files) {
    var known = {};
    try {
      var answer = await fetch(base + "known/", {credentials: "same-origin", headers: {"Accept": "application/json"}});
      if (answer.ok) known = (await answer.json()).files || {};
    } catch (err) { known = {}; }
    var left = [], same = 0, checked = 0;
    var candidates = files.filter(function (f) { var k = known[f.path]; return k && k[0] === f.file.size; });
    for (var i = 0; i < files.length; i++) {
      var f = files[i], k = known[f.path];
      if (!k || k[0] !== f.file.size || !(window.crypto && crypto.subtle)) { left.push(f); continue; }
      checked++;
      say(t.checking.replace("%(done)s", checked).replace("%(total)s", candidates.length));
      var digest = await crypto.subtle.digest("SHA-256", await f.file.arrayBuffer());
      var hex = Array.prototype.map.call(new Uint8Array(digest), function (b) { return b.toString(16).padStart(2, "0"); }).join("");
      if (hex === k[1]) same++; else left.push(f);
    }
    return {files: left, same: same};
  }

  function chosenFolder() {
    var pattern = skipBox && skipBox.checked ? new RegExp(skipBox.getAttribute("data-skip"), "i") : null;
    var files = [], left = 0;
    Array.prototype.forEach.call(folderInput.files, function (file) {
      var path = (file.webkitRelativePath || file.name).split("/").slice(1).join("/") || file.name;
      if (/(^|\/)\./.test(path)) return;  // hidden files of the system (".Spotlight", "._x")
      if (pattern && pattern.test(path)) { left++; return; }
      files.push({path: path, file: file});
    });
    return {files: files, left: left};
  }

  // --- Sending in pieces ----------------------------------------------------------------------------------------
  function post(url, body, type) {
    var headers = {"X-CSRFToken": csrf};
    if (type) headers["Content-Type"] = type;
    return fetch(url, {method: "POST", body: body, headers: headers, credentials: "same-origin", redirect: "manual"});
  }
  function fatal(message) { var e = new Error(message); e.fatal = true; return e; }
  async function json(response) {
    var kind = response.headers.get("Content-Type") || "";
    if (response.type === "opaqueredirect" || response.status === 403) {
      window.location = form.action;  // signed out or asked to sign in again: the page asks
      throw fatal(t.signin);
    }
    if (kind.indexOf("application/json") === -1) {
      if (response.status === 404) throw fatal(t.gone);
      throw new Error(t.failed);  // a gateway error while kindly restarts: tried again
    }
    var found = await response.json();
    if (response.status === 409) throw new Error(found.error || t.failed);  // a piece incomplete: sent again
    if (!response.ok) throw fatal(found.error || t.failed);
    return found;
  }
  async function begin(blob, key) {
    var known = localStorage.getItem(key);
    if (known) {
      var r = await fetch(base + known + "/", {credentials: "same-origin", redirect: "manual"});
      if (r.ok && (r.headers.get("Content-Type") || "").indexOf("json") !== -1) return r.json();
      localStorage.removeItem(key);
    }
    var data = new FormData(form);
    data.delete("archive"); data.delete("folder");
    data.set("size", String(blob.size));
    var started = await json(await post(base + "start/", data));
    localStorage.setItem(key, String(started.id));
    return started;
  }
  async function send(blob, state) {
    var have = {}, done = 0, began = Date.now(), sentNow = 0;
    state.received.forEach(function (n) { have[n] = true; done += Math.min(state.piece_bytes, blob.size - n * state.piece_bytes); });
    for (var n = 0; n < state.pieces; n++) {
      if (have[n]) continue;
      var piece = blob.slice(n * state.piece_bytes, Math.min(blob.size, (n + 1) * state.piece_bytes));
      for (var attempt = 0; ; attempt++) {
        if (cancelled) throw new Error(t.cancelled);
        try {
          await json(await post(base + state.id + "/piece/" + n + "/", piece, "application/octet-stream"));
          break;
        } catch (error) {
          if (error.fatal || attempt >= 30) throw error;
          if (!navigator.onLine) say(t.offline);
          else say(t.retry);
          await sleep(Math.min(60000, 2000 * Math.pow(2, Math.min(attempt, 5))));
        }
      }
      done += piece.size; sentNow += piece.size;
      bar.value = done / blob.size;
      var rate = sentNow / Math.max((Date.now() - began) / 1000, 1);
      var left = Math.round((blob.size - done) / Math.max(rate, 1) / 60);
      say(t.sending.replace("%(done)s", mb(done)).replace("%(total)s", mb(blob.size))
        .replace("%(minutes)s", String(Math.max(left, 1))));
    }
  }

  form.addEventListener("submit", async function (event) {
    var folder = folderInput && folderInput.files.length;
    if (!folder && !(fileInput.files && fileInput.files.length)) return;  // the browser says what is missing
    event.preventDefault();
    if (busy) return;
    busy = true; cancelled = false;
    box.hidden = false; form.querySelector("button[type=submit]").disabled = true;
    try {
      var blob, key;
      if (folder) {
        var chosen = chosenFolder();
        if (!chosen.files.length) throw new Error(t.empty);
        var fresh = await onlyNew(chosen.files);
        if (!fresh.files.length) {
          busy = false; form.querySelector("button[type=submit]").disabled = false;
          say(t.nothing_new);
          return;
        }
        if (fresh.same) say(t.skipped.replace("%(n)s", fresh.same));
        chosen.files = fresh.files;
        blob = await zipFolder(chosen.files);
        key = "kindly-upload:" + base + ":folder:" + chosen.files.length + ":" + blob.size;
      } else {
        blob = fileInput.files[0];
        key = "kindly-upload:" + base + ":" + blob.name + ":" + blob.size + ":" + blob.lastModified;
      }
      var state = await begin(blob, key);
      current = {state: state, key: key};
      await send(blob, state);
      say(t.finishing);
      var finished = await json(await post(base + state.id + "/finish/", new FormData()));
      localStorage.removeItem(key);
      busy = false;
      window.location = finished.next;
    } catch (error) {
      busy = false;
      form.querySelector("button[type=submit]").disabled = false;
      say(error.message + (current && !cancelled ? " " + t.resume : ""));
    }
  });

  stop.addEventListener("click", async function () {
    cancelled = true;
    if (current) {
      try { await post(base + current.state.id + "/drop/", new FormData()); } catch (e) { /* removed after two days */ }
      localStorage.removeItem(current.key);
      current = null;
    }
    busy = false;
    box.hidden = true;
    form.querySelector("button[type=submit]").disabled = false;
  });
  window.addEventListener("beforeunload", function (event) {
    if (busy) { event.preventDefault(); event.returnValue = ""; }
  });
})();
