const apiUrl = process.env.API_URL || "http://127.0.0.1:8000/api";
const backend = new URL(apiUrl).origin;

export default {
  skipTrailingSlashRedirect: true,
  async rewrites() {
    return [
      { source: "/api/:path*", destination: `${apiUrl}/:path*/` },
      { source: "/admin/:path*", destination: `${backend}/admin/:path*/` },
      { source: "/static/:path*", destination: `${backend}/static/:path*` },
    ];
  },
};
