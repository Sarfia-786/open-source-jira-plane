import Head from "next/head";
import { useRouter } from "next/router";
import { observer } from "mobx-react-lite";
import { AdminApp, FirstAdmin, type Section } from "@plane/admin";
import { useApplication, useUser } from "hooks/store";
import { AdminAuthWrapper, UserAuthWrapper } from "layouts/auth-layout";
import { AuthService } from "services/auth.service";
import { InstanceService } from "services/instance.service";

const client = new InstanceService();

const GodMode = observer(() => {
  const { pathname } = useRouter();
  const {
    instance: { instance },
  } = useApplication();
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
            <AdminApp
              client={client}
              instance={instance}
              section={(pathname.split("/")[2] || "") as Section}
              signOut={async () => {
                await signOut();
                window.location.replace("/");
              }}
            />
          </AdminAuthWrapper>
        </UserAuthWrapper>
      )}
    </>
  );
});

export default GodMode;
