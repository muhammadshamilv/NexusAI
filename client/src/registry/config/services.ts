import { api } from '../../common/api.ts'
import type { ModelVersions } from './models.ts'

export const RegistryService = {
  list: () => api.get<ModelVersions>('/model-versions'),
  register: (confirm: boolean) => api.post<ModelVersions>('/model-versions/register', { confirm }),
  activate: (id: number, confirm: boolean) => api.post<ModelVersions>(`/model-versions/${id}/activate`, { confirm }),
}
