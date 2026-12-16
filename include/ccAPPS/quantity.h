#pragma once

namespace ccAPPS {

// FC manufacturing lots count pieces independently of economic/SNP batching.
// Continuous production can explicitly use fc_quantity_unit=0. Operations
// outside the FC policy retain their existing quantity semantics.
inline double productionQuantityUnit(const Operation* operation) {
  if (!operation) return 0.0;
  return operation->getDoubleProperty(
      "fc_quantity_unit",
      operation->getBoolProperty("fc_batch_policy", false) ? 1.0 : 0.0);
}

// A date-only planning command must not implicitly resize a lot when calendar
// fitting inverts duration_per. The scope also covers routing/alternate
// children, and is isolated between concurrent supply-network workers.
inline thread_local unsigned quantityPreservationDepth = 0;
class PreserveOperationPlanQuantity {
 public:
  explicit PreserveOperationPlanQuantity(bool active) : active(active) {
    if (active) ++quantityPreservationDepth;
  }
  PreserveOperationPlanQuantity(const PreserveOperationPlanQuantity&) = delete;
  PreserveOperationPlanQuantity& operator=(const PreserveOperationPlanQuantity&) = delete;
  ~PreserveOperationPlanQuantity() {
    if (active) --quantityPreservationDepth;
  }
 private:
  bool active;
};

}  // namespace ccAPPS
