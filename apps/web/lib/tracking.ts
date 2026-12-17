const { NEXT_PUBLIC_ENABLE_SESSION_RECORDER, NEXT_PUBLIC_SESSION_RECORDER_KEY, NEXT_PUBLIC_PLAUSIBLE_DOMAIN } = import.meta.env;

if (NEXT_PUBLIC_ENABLE_SESSION_RECORDER === "1" && NEXT_PUBLIC_SESSION_RECORDER_KEY) {
  const script = document.createElement("script");
  script.async = true;
  script.src = "https://www.clarity.ms/tag/" + encodeURIComponent(NEXT_PUBLIC_SESSION_RECORDER_KEY);
  document.head.appendChild(script);
}
if (NEXT_PUBLIC_PLAUSIBLE_DOMAIN) {
  const script = document.createElement("script");
  script.dataset.domain = NEXT_PUBLIC_PLAUSIBLE_DOMAIN;
  script.src = "https://plausible.io/js/script.js";
  document.head.appendChild(script);
}
