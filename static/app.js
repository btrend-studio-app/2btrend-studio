// ---------- tabs ----------
document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    ["video", "design", "settings"].forEach((t) => {
      document.getElementById("tab-" + t).classList.toggle("hidden", t !== btn.dataset.tab);
    });
  });
});

// ---------- copy buttons ----------
document.querySelectorAll(".copy-btn").forEach((btn) => {
  btn.addEventListener("click", async () => {
    const el = document.getElementById(btn.dataset.copy);
    try {
      await navigator.clipboard.writeText(el.textContent);
    } catch {
      const r = document.createRange();
      r.selectNodeContents(el);
      const sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(r);
      document.execCommand("copy");
      sel.removeAllRanges();
    }
    btn.textContent = "✅ اتنسخ";
    btn.classList.add("copied");
    setTimeout(() => { btn.textContent = "📋 انسخ"; btn.classList.remove("copied"); }, 1800);
  });
});

const STAGES = {
  "writing the script": "بنكتب سكريبت الإعلان...",
  "recording the voiceover": "بنسجّل التعليق الصوتي بالمصري...",
  "mixing the music": "بنركّب الموسيقى...",
  "done": "خلصنا!",
};
function stageText(s) {
  if (!s) return "شغال...";
  if (STAGES[s]) return STAGES[s];
  if (s.startsWith("scene")) return "بنرسم المشاهد... " + s;
  if (s.startsWith("rendering")) return "بنرسم المشاهد (" + s.split("(")[1];
  if (s.startsWith("assembling")) return "بنجمّع النسخة النهائية (" + s.split("(")[1];
  return s;
}

function captionBlock(cap) {
  return cap ? cap.caption + "\n\n" + cap.hashtags : "";
}

// ---------- video ----------
const form = document.getElementById("ad-form");
const goBtn = document.getElementById("go-btn");
const statusBox = document.getElementById("status");
const statusText = document.getElementById("status-text");
const resultBox = document.getElementById("result");
const errorBox = document.getElementById("error");
const videoList = document.getElementById("video-list");
const videoCaption = document.getElementById("video-caption");

function showError(box, msg) {
  box.textContent = "حصلت مشكلة: " + msg;
  box.classList.remove("hidden");
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  errorBox.classList.add("hidden");
  resultBox.classList.add("hidden");
  statusBox.classList.remove("hidden");
  goBtn.disabled = true;
  statusText.textContent = "بنبدأ الشغل...";

  let jobId;
  try {
    const res = await fetch("/api/generate", { method: "POST", body: new FormData(form) });
    const json = await res.json();
    if (!res.ok) throw new Error(json.error || "server error");
    jobId = json.job_id;
  } catch (err) {
    showError(errorBox, err.message);
    statusBox.classList.add("hidden");
    goBtn.disabled = false;
    return;
  }

  const timer = setInterval(async () => {
    try {
      const res = await fetch("/api/status/" + jobId);
      const job = await res.json();
      statusText.textContent = stageText(job.stage);
      if (job.state === "done") {
        clearInterval(timer);
        statusBox.classList.add("hidden");
        resultBox.classList.remove("hidden");
        goBtn.disabled = false;
        videoList.innerHTML = "";
        job.videos.forEach((v) => {
          const div = document.createElement("div");
          div.className = "video-item";
          const vid = document.createElement("video");
          vid.controls = true; vid.playsInline = true; vid.src = v.url;
          const meta = document.createElement("p");
          meta.className = "meta";
          meta.textContent = v.label + " - " + v.duration_s + " ثانية - " + v.size_mb + "MB ";
          const dl = document.createElement("a");
          dl.className = "dl"; dl.href = v.url; dl.download = "2btrend-ad-" + v.aspect + ".mp4";
          dl.textContent = "⬇️ تحميل";
          meta.appendChild(dl);
          div.appendChild(vid); div.appendChild(meta);
          videoList.appendChild(div);
        });
        videoCaption.textContent = captionBlock(job.caption);
      } else if (job.state === "error") {
        clearInterval(timer);
        statusBox.classList.add("hidden");
        showError(errorBox, job.error || "unknown error");
        goBtn.disabled = false;
      }
    } catch (err) {
      clearInterval(timer);
      statusBox.classList.add("hidden");
      showError(errorBox, err.message);
      goBtn.disabled = false;
    }
  }, 1500);
});

// ---------- design ----------
const dForm = document.getElementById("design-form");
const dBtn = document.getElementById("design-btn");
const dStatus = document.getElementById("design-status");
const dResult = document.getElementById("design-result");
const dError = document.getElementById("design-error");
const dGrid = document.getElementById("design-grid");
const dZip = document.getElementById("design-zip");
const dCaption = document.getElementById("design-caption");

dForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  dError.classList.add("hidden");
  dResult.classList.add("hidden");
  dStatus.classList.remove("hidden");
  dBtn.disabled = true;
  try {
    const res = await fetch("/api/design", { method: "POST", body: new FormData(dForm) });
    const json = await res.json();
    if (!res.ok) throw new Error(json.error || "server error");
    dGrid.innerHTML = "";
    json.images.forEach((img) => {
      const fig = document.createElement("figure");
      const im = document.createElement("img");
      im.src = img.preview; im.alt = img.label;
      const cap = document.createElement("figcaption");
      cap.textContent = img.label + " ";
      const dl = document.createElement("a");
      dl.href = img.url; dl.textContent = "⬇️ تحميل";
      cap.appendChild(dl);
      fig.appendChild(im); fig.appendChild(cap);
      dGrid.appendChild(fig);
    });
    if (json.zip_url) {
      dZip.href = json.zip_url;
      dZip.classList.remove("hidden");
    } else {
      dZip.classList.add("hidden");
    }
    dCaption.textContent = captionBlock(json.caption);
    dResult.classList.remove("hidden");
  } catch (err) {
    showError(dError, err.message);
  } finally {
    dStatus.classList.add("hidden");
    dBtn.disabled = false;
  }
});

// ---------- brand settings ----------
const bForm = document.getElementById("brand-form");
const bSaved = document.getElementById("brand-saved");
bForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const res = await fetch("/api/brand", { method: "POST", body: new FormData(bForm) });
    const json = await res.json();
    if (!res.ok) throw new Error(json.error || "server error");
    bSaved.classList.remove("hidden");
    setTimeout(() => bSaved.classList.add("hidden"), 2500);
  } catch (err) {
    alert("حصلت مشكلة: " + err.message);
  }
});
