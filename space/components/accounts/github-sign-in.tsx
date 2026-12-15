import { useEffect, useState, FC } from "react";
import { startGithubLogin } from "@plane/session";
import { API_BASE_URL } from "helpers/common.helper";
import Image from "next/image";
import { useRouter } from "next/router";
// next-themes
import { useTheme } from "next-themes";
// images
import githubBlackImage from "public/logos/github-black.svg";
import githubWhiteImage from "public/logos/github-white.svg";

type Props = {
  handleSignIn: React.Dispatch<string>;
  clientId: string;
};

export const GitHubSignInButton: FC<Props> = (props) => {
  const { handleSignIn, clientId } = props;
  // states
  const [failed, setFailed] = useState(false);
  const [gitCode, setGitCode] = useState<null | string>(null);

  const router = useRouter();

  const { code, state } = router.query;

  const { theme } = useTheme();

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
        className="flex h-[46px] w-full items-center justify-center gap-2 rounded border border-custom-border-300 p-2 text-sm font-medium text-custom-text-100 duration-300 hover:bg-custom-background-80"
      >
        <Image src={theme === "dark" ? githubWhiteImage : githubBlackImage} height={20} width={20} alt="GitHub Logo" />
        <span>Sign in with GitHub</span>
      </button>
      {failed && <p role="alert">Unable to start GitHub sign-in. Please try again.</p>}
    </div>
  );
};
