/** Empty when the API shares the page's host (nginx routes the calls). */
export function getApiBase(): string {
  const envUrl = import.meta.env.VITE_API_URL as string | undefined;
  if (envUrl) {
    return envUrl.replace(/\/$/, "");
  }
  return "";
}
