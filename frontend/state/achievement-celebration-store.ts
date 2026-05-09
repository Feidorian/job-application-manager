"use client";

import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";
import { immer } from "zustand/middleware/immer";

interface AchievementCelebrationStoreState {
  previousStreak: number;
  previousAchievementIds: string[];
  celebratedGoalKeys: string[];

  consumeNewAchievements: (currentAchievementIds: string[]) => string[];
  consumeNewStreakMilestones: (
    currentStreak: number,
    milestones: number[]
  ) => number[];
  hasCelebratedGoal: (goalKey: string) => boolean;
  markGoalCelebrated: (goalKey: string) => void;
}

const STORAGE_KEY = "jam-achievement-celebration-store";

export const useAchievementCelebrationStore =
  create<AchievementCelebrationStoreState>()(
    persist(
      immer((set, get) => ({
        previousStreak: 0,
        previousAchievementIds: [],
        celebratedGoalKeys: [],
        consumeNewAchievements: (currentAchievementIds) => {
          const previousIds = new Set(get().previousAchievementIds);
          const newIds = currentAchievementIds.filter((id) => !previousIds.has(id));
          set((state) => {
            state.previousAchievementIds = [...currentAchievementIds];
          });
          return newIds;
        },
        consumeNewStreakMilestones: (currentStreak, milestones) => {
          const previousStreak = get().previousStreak;
          const reachedMilestones = milestones.filter(
            (milestone) =>
              currentStreak >= milestone && previousStreak < milestone
          );
          set((state) => {
            state.previousStreak = currentStreak;
          });
          return reachedMilestones;
        },
        hasCelebratedGoal: (goalKey) => get().celebratedGoalKeys.includes(goalKey),
        markGoalCelebrated: (goalKey) =>
          set((state) => {
            if (!state.celebratedGoalKeys.includes(goalKey)) {
              state.celebratedGoalKeys.push(goalKey);
            }
          }),
      })),
      {
        name: STORAGE_KEY,
        storage: createJSONStorage(() => sessionStorage),
        partialize: (state) => ({
          celebratedGoalKeys: state.celebratedGoalKeys,
        }),
      }
    )
  );

