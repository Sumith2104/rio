/**
 * PACD-RAG Shared Authenticated Fetch, JWT Refresh & Protected Media Helper
 * =========================================================================
 * - Automatically attaches `Authorization: Bearer <access_token>` to `/api/` and `/uploads/` requests.
 * - Transparently exchanges `refresh_token` via `/api/auth/refresh` on HTTP 401.
 * - Provides Blob-based helpers for authenticated image previews and PDF downloads
 *   without placing JWTs into query URLs.
 */

(function () {
  const _origFetch = window.fetch.bind(window);
  let _refreshInFlight = null;

  function _isFacultyPage() {
    return (window.location.pathname || "").toLowerCase().includes("faculty");
  }

  window.pacdGetAccessToken = function () {
    if (_isFacultyPage()) {
      return (
        sessionStorage.getItem("faculty_auth_token") ||
        localStorage.getItem("faculty_auth_token") ||
        localStorage.getItem("auth_token") ||
        sessionStorage.getItem("auth_token") ||
        ""
      );
    }
    return (
      sessionStorage.getItem("auth_token") ||
      localStorage.getItem("auth_token") ||
      sessionStorage.getItem("faculty_auth_token") ||
      localStorage.getItem("faculty_auth_token") ||
      ""
    );
  };

  window.pacdGetRefreshToken = function () {
    if (_isFacultyPage()) {
      return (
        sessionStorage.getItem("faculty_refresh_token") ||
        localStorage.getItem("faculty_refresh_token") ||
        localStorage.getItem("refresh_token") ||
        sessionStorage.getItem("refresh_token") ||
        ""
      );
    }
    return (
      sessionStorage.getItem("refresh_token") ||
      localStorage.getItem("refresh_token") ||
      sessionStorage.getItem("faculty_refresh_token") ||
      localStorage.getItem("faculty_refresh_token") ||
      ""
    );
  };

  window.pacdStoreSessionTokens = function (role, accessToken, refreshToken) {
    const r = (role || "").toLowerCase();
    if (r === "faculty" || r === "admin") {
      if (accessToken) {
        sessionStorage.setItem("faculty_auth_token", accessToken);
        localStorage.setItem("faculty_auth_token", accessToken);
      }
      if (refreshToken) {
        sessionStorage.setItem("faculty_refresh_token", refreshToken);
        localStorage.setItem("faculty_refresh_token", refreshToken);
      }
    } else {
      if (accessToken) {
        sessionStorage.setItem("auth_token", accessToken);
        localStorage.setItem("auth_token", accessToken);
      }
      if (refreshToken) {
        sessionStorage.setItem("refresh_token", refreshToken);
        localStorage.setItem("refresh_token", refreshToken);
      }
    }
  };

  async function _tryRefreshAccessToken() {
    if (_refreshInFlight) return _refreshInFlight;
    const rt = window.pacdGetRefreshToken();
    if (!rt) return null;

    _refreshInFlight = (async () => {
      try {
        const res = await _origFetch("/api/auth/refresh", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ refresh_token: rt }),
        });
        if (!res.ok) return null;
        const data = await res.json();
        if (data && data.access_token) {
          const role = _isFacultyPage()
            ? "faculty"
            : localStorage.getItem("auth_role") || "student";
          window.pacdStoreSessionTokens(role, data.access_token, null);
          return data.access_token;
        }
        return null;
      } catch (_) {
        return null;
      } finally {
        _refreshInFlight = null;
      }
    })();
    return _refreshInFlight;
  }

  function _needsAuthHeader(url) {
    if (!url || typeof url !== "string") return false;
    const isProtectedPath = url.includes("/api/") || url.includes("/uploads/");
    if (!isProtectedPath) return false;
    return !(
      url.includes("/api/auth/login") ||
      url.includes("/api/auth/send-otp") ||
      url.includes("/api/auth/verify-otp") ||
      url.includes("/api/auth/refresh")
    );
  }

  window.fetch = async function (input, init) {
    const url = typeof input === "string" ? input : (input && input.url) || "";
    const opts = init ? { ...init } : {};
    const headers = new Headers(opts.headers || {});

    if (_needsAuthHeader(url) && !headers.has("Authorization")) {
      const tok = window.pacdGetAccessToken();
      if (tok) {
        headers.set("Authorization", `Bearer ${tok}`);
      }
    }
    opts.headers = headers;

    let response = await _origFetch(input, opts);
    if (response.status === 401 && _needsAuthHeader(url) && !opts._pacdRetried) {
      const fresh = await _tryRefreshAccessToken();
      if (fresh) {
        const retryHeaders = new Headers(opts.headers || {});
        retryHeaders.set("Authorization", `Bearer ${fresh}`);
        response = await _origFetch(input, { ...opts, headers: retryHeaders, _pacdRetried: true });
      }
    }
    return response;
  };

  window.pacdDownloadProtectedFile = async function (evt, url, filename) {
    if (evt && evt.preventDefault) evt.preventDefault();
    try {
      const res = await window.fetch(url, { method: "GET" });
      if (!res.ok) {
        alert("Sign in required or download unavailable (HTTP " + res.status + ").");
        return false;
      }
      const blob = await res.blob();
      const objUrl = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = objUrl;
      if (filename) a.download = filename;
      else a.target = "_blank";
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(objUrl), 5000);
    } catch (err) {
      alert("Protected download error: " + err.message);
    }
    return false;
  };

  window.pacdHydrateProtectedMedia = async function (rootEl) {
    const scope = rootEl || document;
    const imgs = scope.querySelectorAll("img[data-protected-src]");
    for (const img of imgs) {
      const targetUrl = img.getAttribute("data-protected-src");
      if (!targetUrl || img.dataset.hydrated === "1") continue;
      img.dataset.hydrated = "1";
      try {
        const res = await window.fetch(targetUrl, { method: "GET" });
        if (res.ok) {
          const blob = await res.blob();
          img.src = URL.createObjectURL(blob);
        }
      } catch (_) {}
    }
  };
})();
