import api from "./api";

export interface LoginData {
  email: string;
  password: string;
}

export interface RegisterData {
  name: string;
  email: string;
  password: string;
}

export const login = async (data: LoginData) => {
  const response = await api.post("/auth/login", data);

  return response.data;
};

export const register = async (data: RegisterData) => {
  console.log("DEBUG: register() called with data", data);
  console.log("DEBUG: About to call api.post('/auth/register')");
  const response = await api.post("/auth/register", data);
  console.log("DEBUG: api.post returned", response);

  return response.data;
};