import React from 'react';
import { HashRouter, Navigate, Route, Routes } from 'react-router-dom';

import { AppLayout } from '@/layouts/app-layout';
import { AnimePage } from '@/pages/anime-page';
import { HomePage } from '@/pages/home-page';
import { ScenePage } from '@/pages/scene-page';
import { SearchPage } from '@/pages/search-page';

export function AppRouter() {
  return (
    <HashRouter>
      <Routes>
        <Route element={<AppLayout />}>
          <Route path="/" element={<HomePage />} />
          <Route path="/anime/:animeId" element={<AnimePage />} />
          <Route path="/scene/:sceneId" element={<ScenePage />} />
          <Route path="/search" element={<SearchPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </HashRouter>
  );
}
