let memoryAccessToken = null;

export const setAccessToken = (token) => {
  memoryAccessToken = token;
};

export const getAccessToken = () => {
  return memoryAccessToken;
};

export const clearAccessToken = () => {
  memoryAccessToken = null;
};

const BASE_URL = import.meta.env.VITE_API_BASE_URL || "/api/v1";

let isRefreshing = false;
let refreshSubscribers = [];

const subscribeTokenRefresh = (cb) => {
  refreshSubscribers.push(cb);
};

const onRefreshed = (token) => {
  const subscribers = [...refreshSubscribers];
  refreshSubscribers = [];
  subscribers.forEach((cb) => {
    try {
      cb(token);
    } catch (e) {
      // Prevent callback exceptions from breaking subsequent notifications
    }
  });
};

async function customFetch(endpoint, options = {}, isRetry = false) {
  const url = endpoint.startsWith("http") ? endpoint : `${BASE_URL}${endpoint}`;
  const headers = {
    ...(options.headers || {}),
  };

  // Only set application/json if body is not FormData
  if (!(options.body instanceof FormData) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  if (memoryAccessToken) {
    headers["Authorization"] = `Bearer ${memoryAccessToken}`;
  }

  const config = {
    ...options,
    headers,
    credentials: "include", // Essential for HttpOnly refresh cookie exchange
  };

  try {
    const response = await fetch(url, config);

    // If unauthorized and not already retrying, attempt silent refresh
    if (response.status === 401 && !isRetry && !endpoint.includes("/auth/login") && !endpoint.includes("/auth/register") && !endpoint.includes("/auth/refresh")) {
      if (!isRefreshing) {
        isRefreshing = true;
        try {
          const refreshRes = await fetch(`${BASE_URL}/auth/refresh`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            credentials: "include",
          });

          if (refreshRes.ok) {
            const data = await refreshRes.json();
            setAccessToken(data.access_token);
            isRefreshing = false;
            onRefreshed(data.access_token);
            return customFetch(endpoint, options, true);
          } else {
            clearAccessToken();
            isRefreshing = false;
            onRefreshed(null);
          }
        } catch (err) {
          clearAccessToken();
          isRefreshing = false;
          onRefreshed(null);
        }
      } else {
        // Queue pending requests while refresh completes
        return new Promise((resolve, reject) => {
          subscribeTokenRefresh((newToken) => {
            if (newToken) {
              resolve(customFetch(endpoint, options, true));
            } else {
              reject(new Error("Session expired"));
            }
          });
        });
      }
    }

    if (!response.ok) {
      const contentType = response.headers.get("content-type");
      let data = null;
      try {
        if (contentType && contentType.includes("application/json")) {
          data = await response.json();
        } else {
          data = await response.text();
        }
      } catch (e) {
        data = null;
      }

      const errorMessage =
        (data && data.error && data.error.message) ||
        (data && data.detail) ||
        (typeof data === "string" ? data : "Request failed");
      const error = new Error(errorMessage);
      error.status = response.status;
      error.data = data;
      throw error;
    }

    if (options.responseType === "blob") {
      return await response.blob();
    }

    const contentType = response.headers.get("content-type");
    let data = null;
    if (contentType && contentType.includes("application/json")) {
      data = await response.json();
    } else {
      data = await response.text();
    }

    return data;
  } catch (error) {
    throw error;
  }
}

export const api = {
  get: (endpoint, options) => customFetch(endpoint, { method: "GET", ...options }),
  getBlob: (endpoint, options = {}) =>
    customFetch(endpoint, { method: "GET", responseType: "blob", ...options }),
  post: (endpoint, body, options = {}) => {
    const isFormData = typeof FormData !== "undefined" && body instanceof FormData;
    return customFetch(endpoint, {
      method: "POST",
      body: isFormData ? body : (body ? JSON.stringify(body) : undefined),
      ...options,
    });
  },
  put: (endpoint, body, options = {}) => {
    const isFormData = typeof FormData !== "undefined" && body instanceof FormData;
    return customFetch(endpoint, {
      method: "PUT",
      body: isFormData ? body : (body ? JSON.stringify(body) : undefined),
      ...options,
    });
  },
  delete: (endpoint, options) => customFetch(endpoint, { method: "DELETE", ...options }),
};
