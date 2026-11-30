import { fireEvent, render, screen } from "@testing-library/react";

import { LuAddressFields, type AddressValue } from "./lu-address-fields";

const lookupLuAddress = jest.fn();

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string) => key,
  useLocale: () => "en",
}));

jest.mock("@/lib/clubmgmt-api", () => ({
  lookupLuAddress: (...args: unknown[]) => lookupLuAddress(...args),
}));

const address: AddressValue = {
  postal_code: "",
  locality: "",
  street: "",
  house_number: "",
  line2: "",
  country: "LU",
  use_for_invoice: true,
};

describe("LuAddressFields", () => {
  beforeEach(() => {
    lookupLuAddress.mockReset();
    lookupLuAddress.mockResolvedValue({ postal_code: "1234", localities: [], streets: [], houses: [] });
  });

  it("keeps the logged-in lookup unless a form passes its own", () => {
    const onChange = jest.fn();
    const { rerender } = render(<LuAddressFields value={address} onChange={onChange} />);
    fireEvent.change(screen.getByLabelText("postalCode"), { target: { value: "1234" } });
    expect(lookupLuAddress).toHaveBeenCalledWith("1234");

    const custom = jest.fn().mockResolvedValue({ postal_code: "1234", localities: [], streets: [], houses: [] });
    rerender(<LuAddressFields value={{ ...address, postal_code: "" }} onChange={onChange} lookupAddress={custom} />);
    fireEvent.change(screen.getByLabelText("postalCode"), { target: { value: "2449" } });
    expect(custom).toHaveBeenCalledWith("2449");
    expect(lookupLuAddress).toHaveBeenCalledTimes(1);
  });
});
