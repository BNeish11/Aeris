import { create } from 'zustand'

type UiState = {
  sidebarCollapsed: boolean
  environment: 'live' | 'test'
  setEnvironment: (environment: 'live' | 'test') => void
  toggleSidebar: () => void
}

export const useUiStore = create<UiState>((set) => ({
  sidebarCollapsed: false,
  environment: 'live',
  setEnvironment: (environment) => set({ environment }),
  toggleSidebar: () => set((state) => ({ sidebarCollapsed: !state.sidebarCollapsed })),
}))
