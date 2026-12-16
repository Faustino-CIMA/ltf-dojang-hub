export type PaymentChannels = {
  bank_transfer: boolean;
  wero: boolean;
  payconiq: boolean;
  card: boolean;
};

export const paymentChannelsOn: PaymentChannels = {
  bank_transfer: true,
  wero: true,
  payconiq: true,
  card: true,
};

export function channelOn(channels: Partial<PaymentChannels> | undefined, key: keyof PaymentChannels) {
  return channels?.[key] !== false;
}

export function channelsFromClub(source: Partial<Record<`channel_${keyof PaymentChannels}`, boolean>> | null | undefined): PaymentChannels {
  return {
    bank_transfer: source?.channel_bank_transfer !== false,
    wero: source?.channel_wero !== false,
    payconiq: source?.channel_payconiq !== false,
    card: source?.channel_card !== false,
  };
}
