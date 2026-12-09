// Who may do what (docs/SPEC.md 7.1). Every API request checks one of these actions.
// Today only "admin" is given out (owner's answer Q2, 8 Dec 2026); the other roles are ready for later.

export const ROLES = ['admin', 'engine_owner', 'rnd_lead', 'engineer', 'viewer'] as const;
export type Role = (typeof ROLES)[number];

export const ROLE_LABEL: Record<Role, string> = {
  admin: 'Admin (everything)',
  engine_owner: 'Engine owner',
  rnd_lead: 'R&D lead',
  engineer: 'Costing engineer',
  viewer: 'Viewer',
};

const ALL: Role[] = [...ROLES];
const WORKERS: Role[] = ['admin', 'engine_owner', 'rnd_lead', 'engineer'];

export const PERMISSIONS = {
  'products.view': ALL,
  'products.edit': WORKERS,
  'runs.start': WORKERS,
  'rnd.upload': ['admin', 'rnd_lead'],
  'tuning.edit': ['admin', 'engine_owner'],
  'users.view': ['admin', 'engine_owner'],
  'users.manage': ['admin', 'engine_owner'],
  'audit.view': ['admin', 'engine_owner'],
  'admin.view': ['admin', 'engine_owner'],
  'standards.edit': ['admin', 'engine_owner', 'rnd_lead'],
  'usage.view': ['admin', 'engine_owner'],
} satisfies Record<string, Role[]>;

export type Action = keyof typeof PERMISSIONS;

export function can(role: string, action: Action): boolean {
  return (PERMISSIONS[action] as readonly string[]).includes(role);
}

export function isRole(x: unknown): x is Role {
  return typeof x === 'string' && (ROLES as readonly string[]).includes(x);
}
