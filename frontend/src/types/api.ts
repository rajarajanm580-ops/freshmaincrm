export interface ApiError {
  detail: string;
}

export interface ApiResponse<T> {
  data: T;
  message?: string;
}

export interface PaginatedResponse<T> {
  total: number;
  items: T[];
}

export interface SelectOption {
  label: string;
  value: string | number;
}