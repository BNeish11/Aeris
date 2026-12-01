import { create } from 'zustand'

type UiState = {
  sidebarCollapsed: boolean
  environment: 'live' | 'test'
  aiExecutionMode: 'offline' | 'active'
  setEnvironment: (environment: 'live' | 'test') => void
  setAiExecutionMode: (mode: 'offline' | 'active') => void
  toggleSidebar: () => void
}

export const useUiStore = create<UiState>((set) => ({
  sidebarCollapsed: false,
  environment: 'test',
  aiExecutionMode: 'offline',
  setEnvironment: (environment) => set({ environment }),
  setAiExecutionMode: (aiExecutionMode) => set({ aiExecutionMode }),
  toggleSidebar: () => set((state) => ({ sidebarCollapsed: !state.sidebarCollapsed })),
}))
