"use client";

import { useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useAuth } from "../lib/auth";

/** 로그인 없이 열 수 있는 경로 */
const PUBLIC_PREFIXES = ["/login", "/widget", "/service-chat"];

function isPublic(pathname: string) {
  return PUBLIC_PREFIXES.some((p) => pathname === p || pathname.startsWith(`${p}/`));
}

/**
 * 로그인하지 않았거나 세션이 만료된 사용자를 로그인 화면으로 보낸다.
 * 정적 export에서는 middleware가 동작하지 않으므로 클라이언트에서 처리한다.
 */
export function RouteGuard({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const pathname = usePathname() || "/";
  const router = useRouter();
  const publicPage = isPublic(pathname);

  useEffect(() => {
    if (!loading && !user && !publicPage) {
      const search = typeof window !== "undefined" ? window.location.search : "";
      router.replace(`/login?redirect=${encodeURIComponent(pathname + search)}`);
    }
  }, [loading, user, publicPage, pathname, router]);

  if (publicPage) return <>{children}</>;

  if (loading || !user) {
    return (
      <div className="flex-1 flex items-center justify-center text-gray-500 dark:text-gray-400" role="status">
        {loading ? "로딩 중..." : "로그인 화면으로 이동합니다..."}
      </div>
    );
  }

  return <>{children}</>;
}
