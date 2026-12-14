import { getRepository } from "@/lib/storage/repository-provider";
import type {
  Category,
  CategoryType,
  CreateCategoryInput,
  UpdateCategoryInput,
} from "@/lib/types";

export const categoryService = {
  async listCategories(options?: {
    type?: CategoryType;
    activeOnly?: boolean;
  }): Promise<Category[]> {
    return getRepository().listCategories(options);
  },

  async createCategory(input: CreateCategoryInput): Promise<Category> {
    return getRepository().createCategory(input);
  },

  async updateCategory(
    id: number,
    input: UpdateCategoryInput
  ): Promise<Category> {
    return getRepository().updateCategory(id, input);
  },

  async deleteCategory(id: number): Promise<void> {
    return getRepository().deleteCategory(id);
  },
};
