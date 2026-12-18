import { fireEvent, render, screen } from "@testing-library/react";

import { apiRequest } from "@/lib/api";
import {
  CLUB_FEATURE_DEFAULTS,
  FEDERATION_FEATURE_DEFAULTS,
  resetFeatureStoresForTests,
  saveClubFeatures,
  saveFederationFeatures,
  useClubFeatures,
  useFederationFeatures,
} from "./feature-flags";

jest.mock("@/lib/api", () => ({
  apiRequest: jest.fn(),
}));

const request = apiRequest as jest.Mock;

function FederationScreen() {
  const features = useFederationFeatures();
  return (
    <>
      <nav>{features.national_team ? "National Team" : "National Team hidden"}</nav>
      <span>{features.ltf_data_import ? "Import" : "Import hidden"}</span>
      <span>{features.allow_clubs_print_license_cards ? "Print on" : "Print off"}</span>
      <button type="button" onClick={() => void saveFederationFeatures({ ...features, national_team: false })}>
        Turn national team off
      </button>
    </>
  );
}

function ClubScreen() {
  const features = useClubFeatures(7);
  return (
    <>
      <nav>{features.medico ? "Medico" : "Medico hidden"}</nav>
      <nav>{features.shop ? "Shop" : "Shop hidden"}</nav>
      <button type="button" onClick={() => void saveClubFeatures(7, { ...features, medico: false, shop: false })}>
        Turn club features off
      </button>
    </>
  );
}

beforeEach(() => {
  resetFeatureStoresForTests();
  request.mockReset();
});

describe("feature switches update the open screen", () => {
  it("hides federation navigation as soon as the switch is saved", async () => {
    let releaseLoad: (value: { features: typeof FEDERATION_FEATURE_DEFAULTS }) => void = () => undefined;
    request.mockImplementation((_url: string, init?: { method?: string }) => {
      if (init?.method === "PATCH") {
        return Promise.resolve({ features: { ...FEDERATION_FEATURE_DEFAULTS, national_team: false } });
      }
      return new Promise((resolve) => {
        releaseLoad = resolve;
      });
    });
    render(<FederationScreen />);
    expect(screen.getByText("National Team")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Turn national team off" }));
    expect(screen.getByText("National Team hidden")).toBeInTheDocument();
    releaseLoad({ features: FEDERATION_FEATURE_DEFAULTS });
    await screen.findByText("National Team hidden");
    expect(screen.queryByText("National Team")).not.toBeInTheDocument();
  });

  it("hides club navigation as soon as the club switches are saved", async () => {
    request.mockImplementation((_url: string, init?: { method?: string }) => {
      if (init?.method === "PATCH") {
        return Promise.resolve({ features: { ...CLUB_FEATURE_DEFAULTS, medico: false, shop: false } });
      }
      return Promise.resolve({ features: CLUB_FEATURE_DEFAULTS });
    });
    render(<ClubScreen />);
    expect(await screen.findByText("Medico")).toBeInTheDocument();
    expect(screen.getByText("Shop")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Turn club features off" }));
    expect(screen.getByText("Medico hidden")).toBeInTheDocument();
    expect(screen.getByText("Shop hidden")).toBeInTheDocument();
  });
});
