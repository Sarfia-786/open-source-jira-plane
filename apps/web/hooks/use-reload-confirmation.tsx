import { useCallback, useEffect, useState } from "react";
import { useBeforeUnload, useBlocker } from "react-router";

const useReloadConfirmations = (isActive = true) => {
  const [showAlert, setShowAlert] = useState(false);
  const dirty = isActive && showAlert;
  useBeforeUnload(useCallback((event) => {
    if (!dirty) return;
    event.preventDefault();
    event.returnValue = "";
  }, [dirty]));

  const blocker = useBlocker(dirty);
  useEffect(() => {
    if (blocker.state !== "blocked") return;
    if (window.confirm("Are you sure you want to leave? Changes you made may not be saved.")) blocker.proceed();
    else blocker.reset();
  }, [blocker]);

  return { setShowAlert };
};

export default useReloadConfirmations;
