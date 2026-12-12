import { FC, useEffectEvent, useRef, useCallback } from "react";

import { useGoogleIdentity } from "../../../../use-google-identity";

type Props = {
  handleSignIn: React.Dispatch<any>;
  clientId: string;
  type: "sign_in" | "sign_up";
};

export const GoogleSignInButton: FC<Props> = (props) => {
  const { handleSignIn, clientId, type } = props;
  // refs
  const googleSignInButton = useRef<HTMLDivElement>(null);
  const signIn = useEffectEvent(handleSignIn);

  const loadScript = useCallback(() => {
    if (!googleSignInButton.current) return;

    window?.google?.accounts.id.initialize({
      client_id: clientId,
      callback: (response: unknown) => signIn(response),
    });

    try {
      window?.google?.accounts.id.renderButton(
        googleSignInButton.current,
        {
          type: "standard",
          theme: "outline",
          size: "large",
          logo_alignment: "center",
          text: type === "sign_in" ? "signin_with" : "signup_with",
        } as GsiButtonConfiguration // customization attributes
      );
    } catch (err) {
      console.log(err);
    }

    window?.google?.accounts.id.prompt(); // also display the One Tap dialog
  }, [clientId, type]);

  const cancel = useCallback(() => window?.google?.accounts.id.cancel(), []);
  useGoogleIdentity(loadScript, cancel);

  return <div className="!w-full overflow-hidden rounded" id="googleSignInButton" ref={googleSignInButton} />;
};
