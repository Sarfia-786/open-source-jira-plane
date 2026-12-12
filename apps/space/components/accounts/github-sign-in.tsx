import { useEffect, useState, FC } from "react";
import { Link } from "react-router";
import { useRouter } from "@plane/navigation";
// next-themes
import { useTheme } from "next-themes";
// images
import githubBlackImage from "/logos/github-black.svg?url";
import githubWhiteImage from "/logos/github-white.svg?url";

type Props = {
  handleSignIn: React.Dispatch<string>;
  clientId: string;
};

export const GitHubSignInButton: FC<Props> = (props) => {
  const { handleSignIn, clientId } = props;
  // states
  const [loginCallBackURL, setLoginCallBackURL] = useState(undefined);
  const [gitCode, setGitCode] = useState<null | string>(null);

  const router = useRouter();

  const { code } = router.query;

  const { theme } = useTheme();

  useEffect(() => {
    if (code && !gitCode) {
      setGitCode(code.toString());
      handleSignIn(code.toString());
    }
  }, [code, gitCode, handleSignIn]);

  useEffect(() => {
    const origin = typeof window !== "undefined" && window.location.origin ? window.location.origin : "";
    setLoginCallBackURL(`${origin}${import.meta.env.BASE_URL}` as any);
  }, []);

  return (
    <div className="w-full">
      <Link
        className="w-full"
        to={`https://github.com/login/oauth/authorize?client_id=${clientId}&redirect_uri=${loginCallBackURL}&scope=read:user,user:email`}
      >
        <button className="flex h-[46px] w-full items-center justify-center gap-2 rounded border border-custom-border-300 p-2 text-sm font-medium text-custom-text-100 duration-300 hover:bg-custom-background-80">
          <img
            src={theme === "dark" ? githubWhiteImage : githubBlackImage}
            height={20}
            width={20}
            alt="GitHub Logo"
          />
          <span>Sign in with GitHub</span>
        </button>
      </Link>
    </div>
  );
};
