import { loginDestination } from "@plane/session";
import { useEffect } from "react";
import { useRouter } from "@plane/navigation";
import { observer } from "mobx-react-lite";

// components
import { LoginView } from "components/views";
// store
import { RootStore } from "store/root";
import { useMobxStore } from "lib/mobx/store-provider";

const Index = observer(() => {
  const router = useRouter();
  const nextPath = loginDestination(router.query.next_path);

  const {
    user: { currentUser },
  }: RootStore = useMobxStore();

  useEffect(() => {
    if (nextPath && currentUser?.onboarding_step?.profile_complete) router.replace(nextPath);
  }, [router, nextPath, currentUser]);

  return <LoginView />;
});

export default Index;
