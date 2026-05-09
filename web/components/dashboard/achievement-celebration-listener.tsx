"use client";

import { useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";

import { statsApi } from "@/lib/api";
import {
  fireAchievementConfetti,
  fireGoalConfetti,
  fireStreakConfetti,
} from "@/components/ui/confetti";
import { useAchievementCelebrationStore } from "@/state/achievement-celebration-store";

export function AchievementCelebrationListener() {
  const consumeNewAchievements = useAchievementCelebrationStore(
    (state) => state.consumeNewAchievements
  );
  const consumeNewStreakMilestones = useAchievementCelebrationStore(
    (state) => state.consumeNewStreakMilestones
  );
  const hasCelebratedGoal = useAchievementCelebrationStore(
    (state) => state.hasCelebratedGoal
  );
  const markGoalCelebrated = useAchievementCelebrationStore(
    (state) => state.markGoalCelebrated
  );

  const { data: stats } = useQuery({
    queryKey: ["stats", "summary"],
    queryFn: () => statsApi.summary(),
    refetchInterval: 30000,
  });

  const { data: achievementsList } = useQuery({
    queryKey: ["achievements"],
    queryFn: () => statsApi.achievements(),
    refetchInterval: 30000,
  });

  const { data: goals } = useQuery({
    queryKey: ["goals", "current"],
    queryFn: async () => {
      try {
        const { goalsApi } = await import("@/lib/api");
        return goalsApi.current();
      } catch {
        return null;
      }
    },
    refetchInterval: 30000,
  });

  useEffect(() => {
    if (!stats || !achievementsList) return;

    const achievements = achievementsList.achievements;
    const currentUnlockedIds = achievements
      .filter((achievement) => achievement.unlocked)
      .map((achievement) => achievement.id);

    const newAchievementIds = consumeNewAchievements(currentUnlockedIds);
    for (const id of newAchievementIds) {
      const achievement = achievements.find((item) => item.id === id);
      if (!achievement) continue;

      fireAchievementConfetti();
      toast.success(`Achievement Unlocked: ${achievement.name}!`, {
        description: achievement.description,
        duration: 5000,
      });
    }

    const streakMilestones = [3, 7, 14, 30, 60];
    const reachedMilestones = consumeNewStreakMilestones(
      stats.current_streak,
      streakMilestones
    );
    for (const milestone of reachedMilestones) {
      fireStreakConfetti();
      toast.success(`${milestone}-Day Streak! 🔥`, {
        description: "You're on fire! Keep the momentum going!",
        duration: 5000,
      });
    }
  }, [
    stats,
    achievementsList,
    consumeNewAchievements,
    consumeNewStreakMilestones,
  ]);

  useEffect(() => {
    if (!goals?.weekly) return;

    const weeklyGoal = goals.weekly;
    if (weeklyGoal.current < weeklyGoal.target || weeklyGoal.remaining !== 0) {
      return;
    }

    const goalKey = `weekly-${weeklyGoal.goal?.period_start}`;
    if (hasCelebratedGoal(goalKey)) return;

    fireGoalConfetti();
    toast.success("Weekly Goal Achieved! 🎯", {
      description: `You completed ${weeklyGoal.current} applications this week!`,
      duration: 5000,
    });
    markGoalCelebrated(goalKey);
  }, [goals, hasCelebratedGoal, markGoalCelebrated]);

  return null;
}

