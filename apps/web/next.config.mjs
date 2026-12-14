/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  outputFileTracingIncludes: {
    "/research/media/[name]": ["./research-media/**/*.jpg"],
    "/research/2/[page]": ["./research-pages/2/*.html"],
  },
  async redirects() {
    return [
      {
        source: "/tech",
        destination: "/approach",
        permanent: true,
      },
    ];
  },
};

export default nextConfig;
