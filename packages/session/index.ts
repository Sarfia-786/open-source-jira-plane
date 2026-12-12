import axios, { type AxiosRequestConfig } from "axios";

// Share a single bootstrap between services. Only the masked CSRF token
// belongs in JavaScript. The browser manages both HttpOnly cookies.
const tokens = new Map<string, Promise<string>>();

function csrfToken(baseURL: string): Promise<string> {
  const cached = tokens.get(baseURL);
  if (cached) return cached;
  const pending = axios
    .get(baseURL + "/api/auth/csrf/", { withCredentials: true })
    .then(({ data }) => {
      if (!data.csrf_token) throw new Error("Missing CSRF token");
      return data.csrf_token;
    })
    .catch((error) => {
      tokens.delete(baseURL);
      throw error;
    });
  tokens.set(baseURL, pending);
  return pending;
}

export class APIService {
  constructor(protected baseURL: string) {}

  get(url: string, config: AxiosRequestConfig = {}): Promise<any> {
    return axios.get(this.baseURL + url, { ...config, withCredentials: true });
  }

  private async write(
    method: string,
    url: string,
    data: unknown,
    config: AxiosRequestConfig,
    retry = true,
  ): Promise<any> {
    if (!url.startsWith("/api/")) throw new Error("Expected an API path");
    const pending = csrfToken(this.baseURL);
    const token = await pending;
    try {
      const response = await axios({
        ...config,
        method,
        url: this.baseURL + url,
        data,
        withCredentials: true,
        headers: { ...config.headers, "X-CSRFToken": token },
      });
      if (response.data?.csrf_token)
        tokens.set(this.baseURL, Promise.resolve(response.data.csrf_token));
      return response;
    } catch (error) {
      // A different tab may have rotated the cookie. Only retry the specific
      // authentication rejection that occurs before the view executes.
      if (
        retry &&
        axios.isAxiosError(error) &&
        error.response?.status === 403 &&
        error.response.data?.code === "csrf_failed"
      ) {
        if (tokens.get(this.baseURL) === pending) tokens.delete(this.baseURL);
        return this.write(method, url, data, config, false);
      }
      throw error;
    }
  }

  post(url: string, data = {}, config: AxiosRequestConfig = {}) {
    return this.write("post", url, data, config);
  }

  patch(url: string, data = {}, config: AxiosRequestConfig = {}) {
    return this.write("patch", url, data, config);
  }

  put(url: string, data = {}, config: AxiosRequestConfig = {}) {
    return this.write("put", url, data, config);
  }

  delete(url: string, data?: unknown, config: AxiosRequestConfig = {}) {
    return this.write("delete", url, data, config);
  }

  mediaUpload(url: string, data = {}, config: AxiosRequestConfig = {}) {
    return this.post(url, data, {
      ...config,
      headers: { ...config.headers, "Content-Type": "multipart/form-data" },
    });
  }

  // Pagination links may point outside the API.
  request(config: AxiosRequestConfig) {
    const api = new URL(this.baseURL || "/", window.location.origin);
    const target = new URL(config.url || "/", window.location.origin);
    return axios({ ...config, withCredentials: target.origin === api.origin });
  }
}

export async function startGithubLogin(baseURL: string, clientId: string) {
  const { data } = await new APIService(baseURL).post(
    "/api/social-auth/github/state/",
  );
  const params = new URLSearchParams({
    state: data.state,
    client_id: clientId,
    redirect_uri: window.location.origin + "/",
    scope: "read:user,user:email",
  });
  window.location.assign(
    "https://github.com/login/oauth/authorize?" + params.toString(),
  );
}
