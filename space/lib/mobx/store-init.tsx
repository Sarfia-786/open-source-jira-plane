import { useEffect } from "react";
// mobx store
import { useMobxStore } from "lib/mobx/store-provider";

const MobxStoreInit = () => {
  const { user: userStore } = useMobxStore();

  useEffect(() => {
    userStore.fetchCurrentUser();
  }, [userStore]);

  return <></>;
};

export default MobxStoreInit;
