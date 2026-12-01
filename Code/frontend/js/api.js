// Detetar automaticamente se está em produção ou desenvolvimento
const isProduction =
  window.location.hostname !== "localhost" &&
  window.location.hostname !== "127.0.0.1";

// URL do backend Ngrok
const NGROK_URL = "https://washout-evasion-occupant.ngrok-free.dev";

const API_URL = isProduction ? NGROK_URL : "http://localhost:8000";

export async function refatorarCodigo(code) {
  try {
    const response = await fetch(`${API_URL}/refactor`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "ngrok-skip-browser-warning": "true", // <-- ADICIONADO AQUI
      },
      body: JSON.stringify({
        code,
        max_tokens: 1024,
      }),
    });

    if (!response.ok) {
      const errorData = await response.json();
      throw new Error(
        errorData.detail || `HTTP error! status: ${response.status}`,
      );
    }

    const data = await response.json();

    if (!data.success) {
      throw new Error(data.error || "Erro desconhecido na refatoração");
    }

    return data;
  } catch (error) {
    console.error("Erro na API:", error);
    throw error;
  }
}

export async function checkHealth() {
  try {
    const response = await fetch(`${API_URL}/health`, {
      headers: {
        "ngrok-skip-browser-warning": "true", // <-- ADICIONADO AQUI
      },
    });
    if (!response.ok) return { status: "offline" };
    return await response.json();
  } catch {
    return { status: "offline" };
  }
}
