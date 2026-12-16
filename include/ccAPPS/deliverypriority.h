/* Delivery service is compared by production day, starting at plan.current.
 * The three-day window includes its final boundary; later orders form a
 * fourth, lower-priority group. No calendar-midnight rounding is applied.
 *
 * Hybrid FAS/CP ranking (lower first) when unfinished tiers are active:
 *   0 day-1 alarm (incl. overdue) → 1 unfinished-10 → 2 day-2 alarm →
 *   3 unfinished-20 → 4 day-3 alarm → 5 other. */
#pragma once

#include <string>

namespace ccAPPS {

inline int deliveryPriorityDay(long secondsFromCurrent) {
  if (secondsFromCurrent < 0) return 0;
  if (secondsFromCurrent > 3L * 86400L) return 3;
  return secondsFromCurrent >= 2L * 86400L
             ? 2
             : static_cast<int>(secondsFromCurrent / 86400L);
}

inline bool deliveryAlarmName(const std::string& name) {
  return name.size() >= 9 && name.compare(0, 9, "FC_ALARM_") == 0;
}

// FC ship dates promise delivery through the next shift opening. Keep
// deadlines exact for material constraints; only the KPI bucket is right-closed.
inline int orderDeliveryDay(long secondsFromCurrent, const std::string& name) {
  if (deliveryAlarmName(name) && secondsFromCurrent > 0 &&
      secondsFromCurrent % 86400L == 0)
    --secondsFromCurrent;
  return deliveryPriorityDay(secondsFromCurrent);
}

inline bool deliveryUnfinishedName(const std::string& name) {
  return name.size() >= 8 && name.compare(0, 8, "FC_UNIN_") == 0;
}

inline bool isAlarmDemandName(const std::string& name,
                              const std::string& category) {
  if (category == "预警") return true;
  return deliveryAlarmName(name);
}

/* Maps unfinished priority labels 10/20 onto hybrid ranks 1/3. */
inline int hybridUnfinishedRank(double unfinishedPriority) {
  return unfinishedPriority == 10.0 ? 1 : 3;
}

/* Maps delivery day 0/1/2 onto hybrid ranks 0/2/4; later days → 5. */
inline int hybridAlarmDayRank(int deliveryDay) {
  if (deliveryDay <= 0) return 0;
  if (deliveryDay == 1) return 2;
  if (deliveryDay == 2) return 4;
  return 5;
}

inline int hybridDeliveryRank(bool alarm, bool unfinished, double unfinishedTier,
                              int dueDay) {
  if (unfinished) return hybridUnfinishedRank(unfinishedTier);
  if (alarm) return hybridAlarmDayRank(dueDay);
  return 5;
}

}  // namespace ccAPPS
