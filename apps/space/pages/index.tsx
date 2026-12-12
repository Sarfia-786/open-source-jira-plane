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
  const { next_path } = router.query;

  const {
    user: { currentUser },
  }: RootStore = useMobxStore();

  useEffect(() => {
    if (next_path && currentUser?.onboarding_step?.profile_complete)
      router.replace(next_path.toString());
  }, [router, next_path, currentUser]);

  return <LoginView />;
});

export default Index;
