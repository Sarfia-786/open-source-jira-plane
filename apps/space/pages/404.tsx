import { WORKSPACE_URL } from "constants/seo";
import notFoundImage from "/404.svg?url";

const Custom404Error = () => (
  <div className="relative flex h-full min-h-screen w-screen items-center justify-center py-5">
    <div className="max-w-[700px] space-y-5">
      <div className="flex flex-col items-center gap-3 text-center">
        <div className="relative h-[240px] w-[240px]">
          <img src={notFoundImage} style={{ position: "absolute", inset: 0, width: "100%", height: "100%" }} alt="404- Page not found" />
        </div>
        <div className="text-xl font-medium">Oops! Something went wrong.</div>
        <div className="text-sm text-custom-text-200">
          Sorry, the page you are looking for cannot be found. It may have been removed, had its name changed, or is
          temporarily unavailable.
        </div>
      </div>

      <div className="flex items-center justify-center text-center">
        <a
          href={WORKSPACE_URL}
          className="cursor-pointer select-none rounded-sm border border-gray-200 bg-gray-50 p-1.5 px-2.5 text-sm font-medium text-gray-700 transition-all hover:scale-105 hover:bg-gray-100 hover:text-gray-800"
        >
          Go to your Workspace
        </a>
      </div>
    </div>
  </div>
);

export default Custom404Error;
