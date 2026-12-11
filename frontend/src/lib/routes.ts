import type { UserPublic } from "../types/api";

export function homeRouteForUser(user: UserPublic): string {
  if (user.rol === "ADMIN") return "/admin/usuarios";
  if (user.rol === "MEDICO") return "/medico/agenda";
  return "/recepcion/agenda";
}
