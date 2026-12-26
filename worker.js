async function forwardToGemini(apiKey, model, payload) {
  const aiStudioUrl = `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(model)}:generateContent`;
  let res = await fetch(aiStudioUrl, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "x-goog-api-key": apiKey,
    },
    body: JSON.stringify(payload),
  });

  // Fallback for Vertex AI Express keys (AQ.) if rejected by AI Studio
  if ((res.status === 401 || res.status === 403) && apiKey.startsWith("AQ.")) {
    const vertexUrl = `https://aiplatform.googleapis.com/v1/publishers/google/models/${encodeURIComponent(model)}:generateContent?key=${encodeURIComponent(apiKey)}`;
    res = await fetch(vertexUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  }

  return res;
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (url.pathname === "/api/tailor") {
      if (request.method !== "POST") {
        return new Response("Method Not Allowed", { status: 405 });
      }

      const apiKey = (env.GEMINI_API_KEY || "").trim();
      if (!apiKey) {
        return Response.json(
          { error: { message: "GEMINI_API_KEY secret is not configured on Cloudflare" } },
          { status: 500 }
        );
      }

      let bodyData;
      try {
        bodyData = await request.json();
      } catch {
        return Response.json(
          { error: { message: "Invalid JSON request body" } },
          { status: 400 }
        );
      }

      const { model, systemPrompt, userPrompt, responseSchema } = bodyData || {};
      const payload = {
        systemInstruction: { parts: [{ text: systemPrompt || "" }] },
        contents: [{ role: "user", parts: [{ text: userPrompt || "" }] }],
        generationConfig: {
          temperature: 0.2,
          responseMimeType: "application/json",
          ...(responseSchema ? { responseSchema } : {}),
        },
      };

      const upstream = await forwardToGemini(
        apiKey,
        model || "gemini-2.5-flash",
        payload
      );
      const rawText = await upstream.text();

      return new Response(rawText, {
        status: upstream.status,
        headers: { "Content-Type": "application/json" },
      });
    }

    return env.ASSETS.fetch(request);
  },
};
