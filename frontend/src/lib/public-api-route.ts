const LOCALE_API = /^\/(en|fr|de|lb)(\/api(?:\/.*)?)$/;
const FILE_SEGMENT = /\/[^/]+\.[A-Za-z0-9]+$/;

export function apiPathname(pathname: string): string {
  if (pathname === "/api" || pathname.startsWith("/api/")) {
    return pathname;
  }
  return pathname.match(LOCALE_API)?.[2] ?? "";
}

/** Django's APPEND_SLASH adds a slash and 301s. Next strips a slash and 308s. API rewrites must already match Django. */
export function djangoApiPath(pathname: string): string {
  const apiPath = apiPathname(pathname);
  if (!apiPath) {
    return "";
  }
  if (FILE_SEGMENT.test(apiPath)) {
    return apiPath.replace(/\/+$/, "");
  }
  return apiPath.endsWith("/") ? apiPath : `${apiPath}/`;
}

/** Where an /api request must go. Null means it is a page. "pass" means stay here, with no locale prefix. */
export function rewriteApiRequest(
  pathname: string,
  search: string,
  backendOrigin: string,
  publicHost: string,
): string | "pass" | null {
  const apiPath = djangoApiPath(pathname);
  if (!apiPath) {
    return null;
  }
  const backend = backendOrigin.trim().replace(/\/$/, "");
  if (!backend) {
    return "pass";
  }
  let target: URL;
  try {
    target = new URL(`${apiPath}${search}`, `${backend}/`);
  } catch {
    return "pass";
  }
  if (target.host === publicHost) {
    return "pass";
  }
  return target.toString();
}
