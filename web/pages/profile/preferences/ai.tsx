import { ReactElement } from "react";
import { AIProviderSettings } from "components/core/ai-provider-settings";
import { ProfilePreferenceSettingsLayout } from "layouts/settings-layout/profile/preferences";
import { NextPageWithLayout } from "lib/types";

const PersonalAIPage: NextPageWithLayout = () => (
  <section className="mx-auto mt-10 w-full px-6 pb-8 md:mt-14 lg:px-20">
    <AIProviderSettings />
  </section>
);

PersonalAIPage.getLayout = (page: ReactElement) => (
  <ProfilePreferenceSettingsLayout>{page}</ProfilePreferenceSettingsLayout>
);

export default PersonalAIPage;
