import type { RouteRecordRaw } from 'vue-router';
import ProfilePage from './pages/ProfilePage.vue';

export const profileRoutes: RouteRecordRaw[] = [
  {
    path: '/profile',
    name: 'profile',
    component: ProfilePage,
    props: ({ query }) => ({
      googleOutcome:
        query.google === 'linked' || query.google === 'failed' ? query.google : undefined,
    }),
    meta: { requiresAuth: true, navigationLabel: 'Profile', hideTitle: true },
  },
];
