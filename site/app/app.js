const $ = (s) => document.querySelector(s);
const dialog = $("#tool-dialog");
const content = $("#dialog-content");
const title = $("#dialog-title");
let installPrompt;
let cameraStream;

function calculate(expression) {
  const source = expression.replace(/\s+/g, "");
  let index = 0;
  function primary() {
    if (source[index] === "+" || source[index] === "-") {
      const sign = source[index++] === "-" ? -1 : 1;
      return sign * primary();
    }
    if (source[index] === "(") {
      index++;
      const value = sum();
      if (source[index++] !== ")") throw new Error("Missing closing parenthesis");
      return value;
    }
    const match = source.slice(index).match(/^(?:\d+(?:\.\d*)?|\.\d+)/);
    if (!match) throw new Error("Expected a number");
    index += match[0].length;
    return Number(match[0]);
  }
  function product() {
    let value = primary();
    while (["*", "/", "%"].includes(source[index])) {
      const operator = source[index++], right = primary();
      if ((operator === "/" || operator === "%") && right === 0) throw new Error("Division by zero");
      value = operator === "*" ? value * right : operator === "/" ? value / right : value % right;
    }
    return value;
  }
  function sum() {
    let value = product();
    while (source[index] === "+" || source[index] === "-") {
      const operator = source[index++], right = product();
      value = operator === "+" ? value + right : value - right;
    }
    return value;
  }
  const result = sum();
  if (index !== source.length) throw new Error("Unexpected character");
  return result;
}

function updateStatus() {
  $("#clock").textContent = new Intl.DateTimeFormat(undefined, { hour: "2-digit", minute: "2-digit" }).format(new Date());
  $("#network").textContent = navigator.onLine ? "Online" : "Offline";
}
updateStatus();
setInterval(updateStatus, 30_000);
addEventListener("online", updateStatus);
addEventListener("offline", updateStatus);

if ("serviceWorker" in navigator && location.protocol === "https:") {
  navigator.serviceWorker.register("./sw.js").catch(() => {});
}
addEventListener("beforeinstallprompt", (event) => {
  event.preventDefault(); installPrompt = event; $("#install").hidden = false;
});
$("#install").addEventListener("click", async () => {
  if (!installPrompt) return;
  installPrompt.prompt(); await installPrompt.userChoice; installPrompt = null; $("#install").hidden = true;
});

function show(name, markup) {
  title.textContent = name;
  content.replaceChildren();
  const template = document.createElement("template");
  template.innerHTML = markup;
  content.append(template.content);
  dialog.showModal();
}
function addButton(label, action, href) {
  const a = document.createElement("a"); a.className = "button primary"; a.textContent = label; a.href = href;
  if (href.startsWith("http")) { a.target = "_blank"; a.rel = "noopener noreferrer"; }
  content.append(a);
  if (action) a.addEventListener("click", action);
}

$("#tools").addEventListener("click", async (event) => {
  const tile = event.target.closest("[data-tool]"); if (!tile || tile.tagName === "A") return;
  const tool = tile.dataset.tool;
  if (tool === "notes") {
    show("Notes", '<textarea id="note" aria-label="Note"></textarea><div class="actions"><button class="button primary" id="save-note">Save on this device</button><span id="saved" role="status"></span></div>');
    const note = $("#note"); note.value = localStorage.getItem("kain-web-note") || "";
    $("#save-note").onclick = () => { localStorage.setItem("kain-web-note", note.value); $("#saved").textContent = "Saved"; };
  } else if (tool === "calculator") {
    show("Calculator", '<label for="expression">Expression (numbers and + − × ÷ parentheses)</label><input id="expression" inputmode="decimal" placeholder="12 * (3 + 4)"><button class="button primary" id="calculate">Calculate</button><output id="answer" aria-live="polite"></output>');
    $("#calculate").onclick = () => {
      const expression = $("#expression").value.trim();
      try { const value = calculate(expression); $("#answer").textContent = Number.isFinite(value) ? String(value) : "Result is not finite."; }
      catch { $("#answer").textContent = "Could not calculate that expression."; }
    };
  } else if (tool === "dialer") {
    show("Phone", '<label for="phone-number">Phone number</label><input id="phone-number" type="tel" autocomplete="tel" placeholder="Enter a number"><div class="actions" id="call-action"></div><p class="subhead">Your device’s phone app handles the call. KAIN Web cannot place calls itself.</p>');
    const number = $("#phone-number"); const action = document.createElement("a"); action.className = "button primary"; action.textContent = "Continue to phone app"; action.href = "tel:"; $("#call-action").append(action);
    number.addEventListener("input", () => { action.href = "tel:" + number.value.replace(/[^\d+*#;,]/g, ""); });
  } else if (tool === "messages") {
    show("Messages", '<label for="sms-number">Phone number</label><input id="sms-number" type="tel" autocomplete="tel" placeholder="Enter a number"><label for="sms-text">Message</label><textarea id="sms-text" aria-label="Message"></textarea><div id="sms-action"></div><p class="subhead">Your messaging app handles the message. KAIN Web does not send SMS directly.</p>');
    const number = $("#sms-number"), text = $("#sms-text"); const action = document.createElement("a"); action.className = "button primary"; action.textContent = "Continue to messaging app"; $("#sms-action").append(action);
    const update = () => { action.href = "sms:" + number.value.replace(/[^\d+*#;,]/g, "") + (text.value ? "?body=" + encodeURIComponent(text.value) : ""); };
    number.addEventListener("input", update); text.addEventListener("input", update); update();
  } else if (tool === "camera") {
    show("Camera", '<p class="subhead">Camera access is available only in a secure browser context and after you grant permission.</p><div class="actions"><button class="button primary" id="start-camera">Start camera</button><button class="button" id="stop-camera">Stop camera</button></div><video id="camera-preview" class="preview" autoplay playsinline></video><p id="camera-status" role="status"></p>');
    $("#start-camera").onclick = async () => {
      try { cameraStream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false }); $("#camera-preview").srcObject = cameraStream; $("#camera-status").textContent = "Camera active in this tab."; }
      catch (error) { $("#camera-status").textContent = `Camera unavailable: ${error.message}`; }
    };
    $("#stop-camera").onclick = () => { cameraStream?.getTracks().forEach(track => track.stop()); cameraStream = null; $("#camera-preview").srcObject = null; $("#camera-status").textContent = "Camera stopped."; };
  }
});

$("#search").addEventListener("input", (event) => {
  const q = event.target.value.toLocaleLowerCase();
  document.querySelectorAll("#tools [data-tool]").forEach((item) => { item.hidden = !item.textContent.toLocaleLowerCase().includes(q); });
});
$("#about").addEventListener("click", () => show("Device support", '<p>This browser app works on current phones, tablets, computers, and compatible smart-TV browsers. Install availability and offline features depend on the browser.</p><p>It does not replace the system software or bypass device boot security. Native KAIN OS images are limited to the architectures and devices listed in the install guide.</p>'));
dialog.addEventListener("close", () => { cameraStream?.getTracks().forEach(track => track.stop()); cameraStream = null; });
