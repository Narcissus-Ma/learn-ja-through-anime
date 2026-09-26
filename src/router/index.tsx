import { lazy, Suspense } from 'react';
import { createHashRouter, Navigate, Outlet, RouterProvider } from 'react-router-dom';
import { AuthProvider } from '@/features/auth/auth-provider';
import { RequireAuth } from '@/features/auth/require-auth';
import { LoginPage } from '@/pages/login-page/login-page';
import { AppLayout } from '@/layouts/app-layout';
import { AnimePage } from '@/pages/anime-page';
import { HomePage } from '@/pages/home-page';
import { ScenePage } from '@/pages/scene-page';
import { SearchPage } from '@/pages/search-page';
import { Spin } from 'antd';
const AdminPage = lazy(() =>
  import('@/pages/admin-page/admin-page').then((module) => ({ default: module.AdminPage })),
);
const SystemPage = lazy(() => import('@/pages/admin-system-page/system-page'));
const AnimeList = lazy(() => import('@/pages/admin-anime-page/anime-list-page'));
const AnimeEditor = lazy(() => import('@/pages/admin-anime-page/anime-editor-page'));
const SceneList = lazy(() => import('@/pages/admin-scene-page/scene-list-page'));
const SceneEditor = lazy(() => import('@/pages/admin-scene-page/scene-editor-page'));
const MediaPage = lazy(() => import('@/pages/admin-media-page/media-page'));
const router = createHashRouter([
  {
    element: (
      <AuthProvider>
        <Suspense fallback={<Spin />}>
          <Outlet />
        </Suspense>
      </AuthProvider>
    ),
    children: [
      { path: '/login', element: <LoginPage /> },
      {
        element: <RequireAuth />,
        children: [
          {
            element: <AppLayout />,
            children: [
              { path: '/', element: <HomePage /> },
              { path: '/anime/:animeId', element: <AnimePage /> },
              { path: '/scene/:sceneId', element: <ScenePage /> },
              { path: '/search', element: <SearchPage /> },
              {
                path: '/admin',
                element: <AdminPage />,
                children: [
                  { index: true, element: <Navigate to="animes" replace /> },
                  { path: 'animes', element: <AnimeList /> },
                  { path: 'animes/new', element: <AnimeEditor key="new" /> },
                  { path: 'animes/:animeId/edit', element: <AnimeEditor /> },
                  { path: 'scenes', element: <SceneList /> },
                  { path: 'scenes/new', element: <SceneEditor /> },
                  { path: 'scenes/:sceneId/edit', element: <SceneEditor /> },
                  { path: 'media', element: <MediaPage /> },
                  { path: 'system', element: <SystemPage /> },
                ],
              },
              { path: '*', element: <Navigate to="/" replace /> },
            ],
          },
        ],
      },
    ],
  },
]);
export function AppRouter() {
  return <RouterProvider router={router} />;
}
