export interface SettingsEndpoint {
  method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  path: string;
  description: string;
}

export interface SettingsEndpointGroup {
  id: string;
  title: string;
  endpoints: readonly SettingsEndpoint[];
}

export interface SettingsDetailRow {
  label: string;
  value: string;
}

export interface SettingsDetail {
  title: string;
  description: string;
  rows: readonly SettingsDetailRow[];
}
