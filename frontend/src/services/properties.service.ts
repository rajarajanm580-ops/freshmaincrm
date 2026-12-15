
import { apiRequest } from "./api";
import type {
  RealEstateProject,
  PropertyInventory,
  PropertyType,
} from "../types/property";

export interface ProjectsResponse {
  total: number;
  projects: RealEstateProject[];
}

export interface InventoryResponse {
  project_id: number;
  total: number;
  properties: PropertyInventory[];
}

export interface CreateProjectRequest {
  project_name: string;
  project_type: PropertyType;
  district: string;
  location: string;
  area_locality?: string;
  starting_price: number;
  description?: string;
  photo_urls?: string[];
}

export interface CreatePropertyRequest {
  project_id: number;
  property_name: string;
  property_type: string;
  price: number;
  area_sqft?: number;
  bhk?: number;
  description?: string;
  availability_status?: string;
  photo_urls?: string[];
}

export interface PropertySearchParams {
  property_type?: PropertyType;
  min_budget?: number;
  max_budget?: number;
  min_area?: number;
  max_area?: number;
  bhk?: number;
  location?: string;
  district?: string;
  districts?: string[];
}

export interface PropertySearchResult {
  property: PropertyInventory;
  project: RealEstateProject;
}

export interface PropertySearchResponse {
  total: number;
  results: PropertySearchResult[];
}

export const propertiesService = {
  async getProjects(): Promise<ProjectsResponse> {
    return apiRequest<ProjectsResponse>("/api/v1/properties/projects");
  },

  async createProject(
    payload: CreateProjectRequest
  ): Promise<RealEstateProject> {
    return apiRequest<RealEstateProject>("/api/v1/properties/projects", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  async getProjectsByType(
    propertyType: PropertyType
  ): Promise<ProjectsResponse> {
    return apiRequest<ProjectsResponse>(
      `/api/v1/properties/projects/type/${encodeURIComponent(propertyType)}`
    );
  },

  async getProjectInventory(projectId: number): Promise<InventoryResponse> {
    return apiRequest<InventoryResponse>(
      `/api/v1/properties/projects/${projectId}/inventory`
    );
  },

  async createProperty(
    payload: CreatePropertyRequest
  ): Promise<PropertyInventory> {
    return apiRequest<PropertyInventory>("/api/v1/properties/inventory", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  async getProperty(propertyId: number): Promise<PropertyInventory> {
    return apiRequest<PropertyInventory>(
      `/api/v1/properties/inventory/${propertyId}`
    );
  },

  async searchProperties(
    filters: PropertySearchParams
  ): Promise<PropertySearchResponse> {
    const params = new URLSearchParams();

    Object.entries(filters).forEach(([key, value]) => {
      if (value === undefined || value === null || value === "") {
        return;
      }

      if (Array.isArray(value)) {
        value.forEach((item) => params.append(key, String(item)));
      } else {
        params.append(key, String(value));
      }
    });

    const query = params.toString();

    return apiRequest<PropertySearchResponse>(
      `/api/v1/properties/search${query ? `?${query}` : ""}`
    );
  },
};
