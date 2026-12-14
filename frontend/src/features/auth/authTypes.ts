export type User = {
  id: string;
  name: string;
  email: string;
  year?: string | null;
  department?: string | null;
  skills: string[];
  interests: string[];
};

export type AuthResponse = {
  access_token: string;
  token_type?: string;
  user?: User;
};

export type LoginRequest = { email: string; password: string };
export type RegisterRequest = { name: string; email: string; password: string };
