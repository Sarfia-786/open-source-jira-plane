import Head from "next/head";
import { useRouter } from "next/router";
import { observer } from "mobx-react-lite";
import { AdminApp, AdminNavigation, FirstAdmin, type Section } from "@plane/admin";
import { SidebarHamburgerToggle } from "components/core/sidebar/sidebar-menu-hamburger-toggle";
import { SidebarCollapseButton, SidebarPanel } from "components/navigation/sidebar-panel";
import { useApplication, useUser } from "hooks/store";
import { AdminAuthWrapper, UserAuthWrapper } from "layouts/auth-layout";
import { AuthService } from "services/auth.service";
import { InstanceService } from "services/instance.service";

const client = new InstanceService();

const GodMode = observer(() => {
  const { pathname } = useRouter();
  const {
    instance: { instance },
    theme,
  } = useApplication();
  const section = (pathname.split("/")[2] || "") as Section;
  const { signOut } = useUser();
  if (!instance) return null;
  if (instance.is_activated === false) {
    return (
      <p role="alert" className="p-6">
        The server must finish instance registration before setup. Refresh this page once the API is ready.
      </p>
    );
  }

  return (
    <>
      <Head>
        <title>God Mode · Instance settings</title>
      </Head>
      {!instance.is_setup_done ? (
        <FirstAdmin
          register={async (email, password) => {
            await new AuthService().instanceAdminSignIn({ email, password });
            window.location.replace("/god-mode");
          }}
        />
      ) : (
        <UserAuthWrapper>
          <AdminAuthWrapper>
            <div className="flex h-screen overflow-hidden bg-custom-background-90 text-custom-text-100">
              <SidebarPanel label="Instance navigation">
                <div className="hidden justify-end px-3 pt-3 md:flex">
                  <SidebarCollapseButton />
                </div>
                <AdminNavigation
                  instance={instance}
                  section={section}
                  collapsed={!theme.isMobileSidebar && theme.sidebarCollapsed}
                  signOut={async () => {
                    await signOut();
                    window.location.replace("/");
                  }}
                />
              </SidebarPanel>
              <div className="flex min-w-0 flex-1 flex-col">
                <div className="flex items-center gap-2 border-b border-custom-border-200 p-2 md:hidden">
                  <SidebarHamburgerToggle />
                  God Mode
                </div>
                <AdminApp client={client} instance={instance} section={section} />
              </div>
            </div>
          </AdminAuthWrapper>
        </UserAuthWrapper>
      )}
    </>
  );
});

export default GodMode;
