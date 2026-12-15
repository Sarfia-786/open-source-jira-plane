// react
import { useEffect, useState, FC } from "react";
// next
import { startGithubLogin } from "@plane/session";
import { API_BASE_URL } from "helpers/common.helper";
import Image from "next/image";
import { useRouter } from "next/router";
import { useTheme } from "next-themes";
// images
import githubLightModeImage from "/public/logos/github-black.png";
import githubDarkModeImage from "/public/logos/github-dark.svg";

type Props = {
  handleSignIn: React.Dispatch<string>;
  clientId: string;
  type: "sign_in" | "sign_up";
};

export const GitHubSignInButton: FC<Props> = (props) => {
  const { handleSignIn, clientId, type } = props;
  // states
  const [failed, setFailed] = useState(false);
  const [gitCode, setGitCode] = useState<null | string>(null);
  // router
  const {
    query: { code, state },
  } = useRouter();
  // theme
  const { resolvedTheme } = useTheme();

  useEffect(() => {
    if (code && state && !gitCode) {
      setGitCode(code.toString());
      handleSignIn(code.toString());
    }
  }, [code, state, gitCode, handleSignIn]);

  return (
    <div className="w-full">
      <button
        type="button"
        onClick={() => {
          setFailed(false);
          startGithubLogin(API_BASE_URL, clientId).catch(() => setFailed(true));
        }}
        className={`flex h-[42px] w-full items-center justify-center gap-2 rounded border px-2 text-sm font-medium text-custom-text-100 duration-300 hover:bg-onboarding-background-300 ${
          resolvedTheme === "dark" ? "border-[#43484F] bg-[#2F3135]" : "border-[#D9E4FF]"
        }`}
      >
        <Image
          src={resolvedTheme === "dark" ? githubDarkModeImage : githubLightModeImage}
          height={20}
          width={20}
          alt="GitHub Logo"
        />
        <span className="text-onboarding-text-200">{type === "sign_in" ? "Sign-in" : "Sign-up"} with GitHub</span>
      </button>
      {failed && <p role="alert">Unable to start GitHub sign-in. Please try again.</p>}
    </div>
  );
};
