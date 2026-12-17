import { observable, action, makeObservable, runInAction } from "mobx";
import type { IInstance } from "@plane/types";
import { InstanceService } from "services/instance.service";

export interface IInstanceStore {
  instance: IInstance | null;
  fetchInstanceInfo: () => Promise<IInstance>;
}

// Only public bootstrap data belongs in the global store. Admin state lives
// inside the authenticated portal and is discarded when leaving God Mode.
export class InstanceStore implements IInstanceStore {
  instance: IInstance | null = null;
  private readonly service = new InstanceService();

  constructor() {
    makeObservable(this, {
      instance: observable.ref,
      fetchInstanceInfo: action,
    });
  }

  fetchInstanceInfo = async () => {
    const instance = await this.service.getInstanceInfo();
    runInAction(() => {
      this.instance = instance;
    });
    return instance;
  };
}
