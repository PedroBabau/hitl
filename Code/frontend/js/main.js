import { refatorarCodigo, checkHealth } from "./api.js";

// ============================================
// ESPERAR O DOM CARREGAR
// ============================================
document.addEventListener("DOMContentLoaded", () => {
  initApp();
});

function initApp() {
  // ============================================
  // ELEMENTOS DA UI
  // ============================================
  const codeInput = document.getElementById("code-input");
  const refactorBtn = document.getElementById("refactor-btn");
  const resultArea = document.getElementById("result-area");
  const refactoredCodeEl = document.getElementById("refactored-code");
  const acceptBtn = document.getElementById("accept-btn");
  const rejectBtn = document.getElementById("reject-btn");
  const retryBtn = document.getElementById("retry-btn");
  const copyBtn = document.getElementById("copy-btn");
  const confidenceBar = document.getElementById("confidence-bar");
  const confidenceText = document.getElementById("confidence-text");

  // ============================================
  // ESTADO
  // ============================================
  let isProcessing = false;

  // ============================================
  // FUNÇÃO DE REFATORAÇÃO
  // ============================================
  async function handleRefactor() {
    const code = codeInput.value.trim();
    if (!code) {
      alert("⚠️ Por favor, cole um código para refatorar.");
      return;
    }

    isProcessing = true;
    refactorBtn.disabled = true;
    refactorBtn.textContent = "⏳ Processando...";
    resultArea.style.display = "none";

    try {
      const result = await refatorarCodigo(code);

      refactoredCodeEl.textContent = result.refactored_code;

      const confidence = result.confidence_level || 0.7;
      updateConfidenceDisplay(confidence);

      // Mostrar área de resultados com os botões
      resultArea.style.display = "flex";
      acceptBtn.disabled = false;
      rejectBtn.disabled = false;
      retryBtn.disabled = false;
    } catch (error) {
      console.error("Erro na refatoração:", error);
      alert("❌ Erro ao refatorar. Tente novamente.");
    } finally {
      isProcessing = false;
      refactorBtn.disabled = false;
      refactorBtn.textContent = "🔄 Refatorar Código";
    }
  }

  // ============================================
  // ATUALIZAR BARRA DE CONFIANÇA
  // ============================================
  function updateConfidenceDisplay(confidence) {
    const percentage = (confidence * 100).toFixed(0);
    confidenceBar.style.width = `${percentage}%`;
    confidenceBar.style.background =
      confidence > 0.7
        ? "linear-gradient(90deg, #00c853, #00e676)"
        : confidence > 0.4
          ? "linear-gradient(90deg, #ff9800, #ffc107)"
          : "linear-gradient(90deg, #d32f2f, #f44336)";
    confidenceText.textContent = `${percentage}%`;
  }

  // ============================================
  // BOTÃO COPIAR
  // ============================================
  copyBtn?.addEventListener("click", () => {
    const code = refactoredCodeEl.textContent;
    navigator.clipboard
      .writeText(code)
      .then(() => {
        copyBtn.textContent = "✅ Copiado!";
        setTimeout(() => {
          copyBtn.textContent = "📋 Copiar";
        }, 2000);
      })
      .catch((err) => {
        console.error("Erro ao copiar:", err);
        copyBtn.textContent = "❌ Erro";
        setTimeout(() => {
          copyBtn.textContent = "📋 Copiar";
        }, 2000);
      });
  });

  // ============================================
  // EVENT LISTENERS
  // ============================================
  refactorBtn.addEventListener("click", handleRefactor);

  acceptBtn.addEventListener("click", () => {
    alert("✅ Código aceite! A usar versão refatorada.");
    resultArea.style.display = "none";
    // Limpar a barra de confiança
    confidenceBar.style.width = "0%";
    confidenceText.textContent = "—%";
  });

  rejectBtn.addEventListener("click", () => {
    alert("❌ Código rejeitado. Pode tentar novamente.");
    resultArea.style.display = "none";
    // Limpar a barra de confiança
    confidenceBar.style.width = "0%";
    confidenceText.textContent = "—%";
  });

  retryBtn.addEventListener("click", handleRefactor);

  codeInput.addEventListener("keydown", (e) => {
    if (e.ctrlKey && e.key === "Enter") {
      e.preventDefault();
      handleRefactor();
    }
  });

  // ============================================
  // INICIALIZAÇÃO
  // ============================================
  confidenceText.textContent = "—%";

  checkHealth()
    .then((status) => {
      if (status.status === "online") {
        console.log("✅ Backend conectado.");
      } else {
        console.warn("⚠️ Backend offline.");
      }
    })
    .catch(() => {
      console.warn("⚠️ Backend offline.");
    });
}
