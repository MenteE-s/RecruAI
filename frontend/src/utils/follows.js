import { api } from "./apiClient";

export async function getFollows() {
  try {
    const data = await api.get("/api/company-follows");
    return Array.isArray(data) ? data : [];
  } catch {
    return [];
  }
}

export async function followOrg(organizationId) {
  return api.post("/api/company-follows", {
    organization_id: organizationId,
  });
}

export async function unfollowOrg(organizationId) {
  await api.del(`/api/company-follows/${organizationId}`);
  return true;
}

export async function checkFollow(organizationId) {
  if (!organizationId) return false;
  try {
    const data = await api.get(
      `/api/company-follows/check?organization_id=${organizationId}`
    );
    return !!data.following;
  } catch {
    return false;
  }
}
