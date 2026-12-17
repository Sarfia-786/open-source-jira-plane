import React from "react";

import { Link } from "react-router";

// layouts
import DefaultLayout from "layouts/default-layout";
// ui
import { Button } from "@plane/ui";
// images
import Image404 from "/404.svg?url";
// types

const PageNotFound = () => (
  <DefaultLayout>
    <div className="grid h-full place-items-center p-4">
      <div className="space-y-8 text-center">
        <div className="relative mx-auto h-60 w-60 lg:h-80 lg:w-80">
          <img src={Image404} style={{ position: "absolute", inset: 0, width: "100%", height: "100%" }} alt="404- Page not found" />
        </div>
        <div className="space-y-2">
          <h3 className="text-lg font-semibold">Oops! Something went wrong.</h3>
          <p className="text-sm text-custom-text-200">
            Sorry, the page you are looking for cannot be found. It may have been removed, had its name changed, or is
            temporarily unavailable.
          </p>
        </div>
        <Link to="/">
          <span className="flex justify-center">
            <Button variant="neutral-primary" size="md">
              Go to Home
            </Button>
          </span>
        </Link>
      </div>
    </div>
  </DefaultLayout>
);

export default PageNotFound;
