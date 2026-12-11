import { NextRequest, NextResponse } from "next/server";

const backend = process.env.BACKEND_URL ?? "http://localhost:8000";
const cookieName = "docmind_session";
const allowedRoots = new Set(["auth", "admin", "documents", "upload", "ask"]);

async function forward(request: NextRequest) {
  const path = request.nextUrl.searchParams.get("path") ?? "";
  const parts = path.split("/").filter(Boolean);
  if (!path.startsWith("/") || path.startsWith("//") || parts.some((part) => part === "..") ||
      !allowedRoots.has(parts[0])) {
    return NextResponse.json({ detail: "Invalid API path" }, { status: 400 });
  }

  const token = request.cookies.get(cookieName)?.value;
  const headers = new Headers();
  const contentType = request.headers.get("content-type");
  if (contentType) headers.set("content-type", contentType);
  if (token) headers.set("authorization", `Bearer ${token}`);
  const upstream = await fetch(`${backend}${path}`, {
    method: request.method,
    headers,
    body: request.method === "GET" ? undefined : await request.arrayBuffer(),
    cache: "no-store",
  });

  if (path === "/auth/login" && upstream.ok) {
    const result = await upstream.json();
    const response = NextResponse.json(result.user);
    response.cookies.set(cookieName, result.token, {
      httpOnly: true,
      sameSite: "lax",
      secure: process.env.NODE_ENV === "production" &&
        process.env.COOKIE_SECURE === "true",
      path: "/",
      maxAge: 8 * 60 * 60,
    });
    return response;
  }
  if (path === "/auth/logout") {
    const response = NextResponse.json({ ok: true });
    response.cookies.delete(cookieName);
    return response;
  }
  return new NextResponse(upstream.body, {
    status: upstream.status,
    headers: {
      "content-type": upstream.headers.get("content-type") ?? "application/json",
      "cache-control": "no-store",
    },
  });
}

export { forward as GET, forward as POST, forward as DELETE };
