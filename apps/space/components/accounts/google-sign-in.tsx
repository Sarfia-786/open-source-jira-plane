import { FC, useEffectEvent, useRef, useCallback } from "react";

import { useGoogleIdentity } from "../../../use-google-identity";

type Props = {
  clientId: string;
  handleSignIn: React.Dispatch<any>;
};

export const GoogleSignInButton: FC<Props> = (props) => {
  const { handleSignIn, clientId } = props;
  // refs
  const googleSignInButton = useRef<HTMLDivElement>(null);
  const signIn = useEffectEvent(handleSignIn);

  const loadScript = useCallback(() => {
    if (!googleSignInButton.current) return;

    (window as any)?.google?.accounts.id.initialize({
      client_id: clientId,
      callback: (response: unknown) => signIn(response),
    });

    try {
      (window as any)?.google?.accounts.id.renderButton(
        googleSignInButton.current,
        {
          type: "standard",
          theme: "outline",
          size: "large",
          logo_alignment: "center",
          text: "signin_with",
          width: 384,
        } as GsiButtonConfiguration // customization attributes
      );
    } catch (err) {
      console.log(err);
    }

    (window as any)?.google?.accounts.id.prompt(); // also display the One Tap dialog
  }, [clientId]);

  const cancel = useCallback(() => (window as any)?.google?.accounts.id.cancel(), []);
  useGoogleIdentity(loadScript, cancel);

  return <div className="!w-full overflow-hidden rounded" id="googleSignInButton" ref={googleSignInButton} />;
};
