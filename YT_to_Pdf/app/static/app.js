(function () {
  const form = document.getElementById("generate-form");
  const submitBtn = document.getElementById("submit-btn");
  const statusCard = document.getElementById("status-card");
  const statusText = document.getElementById("status-text");
  const progressFill = document.getElementById("progress-fill");
  const errorCard = document.getElementById("error-card");
  const errorText = document.getElementById("error-text");

  const stages = [
    "Validating URL...",
    "Fetching transcript...",
    "Detecting topics...",
    "Generating layered summary...",
    "Building visuals...",
    "Rendering PDF...",
  ];

  let progressTimer = null;
  let stageTimer = null;
  let progress = 0;

  function parseFileName(response) {
    const contentDisposition = response.headers.get("Content-Disposition") || "";
    const match = contentDisposition.match(/filename="([^"]+)"/i);
    return match ? match[1] : "youtube-learning-guide.pdf";
  }

  function clearTimers() {
    if (progressTimer) {
      clearInterval(progressTimer);
      progressTimer = null;
    }
    if (stageTimer) {
      clearInterval(stageTimer);
      stageTimer = null;
    }
  }

  function showError(message) {
    errorText.textContent = message;
    errorCard.classList.remove("hidden");
  }

  function hideError() {
    errorText.textContent = "";
    errorCard.classList.add("hidden");
  }

  function setLoading(isLoading) {
    submitBtn.disabled = isLoading;
    submitBtn.textContent = isLoading ? "Generating..." : "Generate and Download PDF";
  }

  function startStatus() {
    progress = 4;
    progressFill.style.width = `${progress}%`;
    statusText.textContent = stages[0];
    statusCard.classList.remove("hidden");

    let stageIdx = 0;
    stageTimer = setInterval(() => {
      stageIdx = Math.min(stageIdx + 1, stages.length - 1);
      statusText.textContent = stages[stageIdx];
    }, 1800);

    progressTimer = setInterval(() => {
      progress = Math.min(progress + Math.random() * 10 + 3, 92);
      progressFill.style.width = `${progress.toFixed(1)}%`;
    }, 720);
  }

  function finishStatus() {
    clearTimers();
    progressFill.style.width = "100%";
    statusText.textContent = "Done. Download started.";
    setTimeout(() => {
      statusCard.classList.add("hidden");
      progressFill.style.width = "0%";
    }, 1400);
  }

  function failStatus() {
    clearTimers();
    progressFill.style.width = "0%";
    statusCard.classList.add("hidden");
  }

  function isYouTubeUrl(url) {
    return /(?:youtube\.com\/watch\?v=|youtu\.be\/|youtube\.com\/shorts\/)/i.test(url);
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    hideError();

    const urlValue = (document.getElementById("youtube_url").value || "").trim();
    if (!isYouTubeUrl(urlValue)) {
      showError("Please enter a valid YouTube URL.");
      return;
    }

    setLoading(true);
    startStatus();

    try {
      const formData = new FormData(form);
      const response = await fetch(form.action, {
        method: "POST",
        body: formData,
      });

      if (!response.ok) {
        let message = `Request failed (${response.status})`;
        const contentType = response.headers.get("content-type") || "";
        if (contentType.includes("application/json")) {
          const payload = await response.json();
          message = payload.detail || message;
        } else {
          const text = await response.text();
          if (text) {
            message = text;
          }
        }
        throw new Error(message);
      }

      const blob = await response.blob();
      const fileName = parseFileName(response);
      const objectUrl = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = objectUrl;
      link.download = fileName;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(objectUrl);

      finishStatus();
    } catch (error) {
      failStatus();
      showError(error.message || "Could not generate PDF.");
    } finally {
      setLoading(false);
    }
  });
})();
