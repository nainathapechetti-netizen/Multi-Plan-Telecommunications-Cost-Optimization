from dataclasses import dataclass, field
from typing import List, Optional
import math


@dataclass(frozen=True)
class TelecomPlan:
    """Represents a prepaid or postpaid mobile tariff plan."""
    plan_id: str
    provider: str
    plan_name: str
    base_price: float
    validity_days: int
    # Data quota: specify either daily_data_gb OR pooled_data_gb (both None = unlimited)
    daily_data_gb: Optional[float] = None
    pooled_data_gb: Optional[float] = None
    # Voice & SMS quotas (None = unlimited)
    included_voice_mins: Optional[int] = None
    included_sms: Optional[int] = None
    # Overage / top-up rates
    excess_data_rate_per_gb: float = 10.0
    excess_voice_rate_per_min: float = 0.50
    excess_sms_rate_per_msg: float = 1.00
    # Tax & network flags
    gst_pct: float = 18.0
    price_includes_gst: bool = False
    includes_5g: bool = True


@dataclass(frozen=True)
class UserConstraints:
    """User's expected usage profile and hard eligibility constraints."""
    avg_daily_data_gb: float
    total_voice_mins: int
    total_sms: int
    evaluation_days: int = 30
    min_validity_days: int = 28
    max_total_budget: float = 1000.0
    require_5g: bool = False
    allowed_providers: Optional[List[str]] = None


@dataclass
class PlanEvaluationResult:
    """Itemized cost breakdown, overages, eligibility status, and ranking metrics."""
    plan: TelecomPlan
    is_eligible: bool
    rejection_reasons: List[str] = field(default_factory=list)
    recharges_required: int = 1
    base_cost: float = 0.0
    excess_data_gb: float = 0.0
    excess_data_cost: float = 0.0
    excess_voice_mins: int = 0
    excess_voice_cost: float = 0.0
    excess_sms_count: int = 0
    excess_sms_cost: float = 0.0
    total_excess_cost: float = 0.0
    gst_amount: float = 0.0
    total_horizon_cost: float = 0.0
    effective_daily_cost: float = 0.0
    is_optimal: bool = False


class TelecomPlanOptimizer:
    """Evaluates mobile plans against usage, validity, and budget constraints."""

    def _validate_inputs(self, plan: TelecomPlan, user: UserConstraints) -> None:
        if plan.validity_days <= 0 or plan.base_price < 0:
            raise ValueError(f"Invalid price or validity on plan '{plan.plan_id}'.")
        if plan.daily_data_gb is not None and plan.pooled_data_gb is not None:
            raise ValueError(
                f"Plan '{plan.plan_id}' cannot define both daily_data_gb and pooled_data_gb."
            )
        if user.evaluation_days <= 0 or user.min_validity_days <= 0:
            raise ValueError("Evaluation days and minimum validity must be positive.")
        if user.avg_daily_data_gb < 0 or user.total_voice_mins < 0 or user.total_sms < 0:
            raise ValueError("Usage metrics cannot be negative.")

    def evaluate_plan(self, plan: TelecomPlan, user: UserConstraints) -> PlanEvaluationResult:
        """Calculates base cost, excess charges, taxes, and constraint eligibility for one plan."""
        self._validate_inputs(plan, user)
        reasons: List[str] = []

        # 1. Hard Constraint Checks (Validity, Provider, 5G)
        if plan.validity_days < user.min_validity_days:
            reasons.append(
                f"Validity ({plan.validity_days}d) < minimum required ({user.min_validity_days}d)"
            )

        if user.allowed_providers and plan.provider not in user.allowed_providers:
            reasons.append(f"Provider '{plan.provider}' excluded by user preference")

        if user.require_5g and not plan.includes_5g:
            reasons.append("Plan lacks required 5G access")

        # 2. Cycle Normalization across the evaluation horizon
        cycles = max(1, math.ceil(user.evaluation_days / plan.validity_days))
        pre_tax_base = (
            (plan.base_price / (1.0 + plan.gst_pct / 100.0)) * cycles
            if plan.price_includes_gst
            else plan.base_price * cycles
        )

        # 3. Excess Data Calculation (daily reset vs pooled cycle allowance)
        if plan.daily_data_gb is not None:
            daily_overage = max(0.0, user.avg_daily_data_gb - plan.daily_data_gb)
            excess_data_gb = daily_overage * user.evaluation_days
        elif plan.pooled_data_gb is not None:
            total_needed_gb = user.avg_daily_data_gb * user.evaluation_days
            total_included_gb = plan.pooled_data_gb * cycles
            excess_data_gb = max(0.0, total_needed_gb - total_included_gb)
        else:
            excess_data_gb = 0.0  # Unlimited data

        excess_data_cost = excess_data_gb * plan.excess_data_rate_per_gb

        # 4. Excess Voice Calculation
        if plan.included_voice_mins is not None:
            excess_voice_mins = max(0, user.total_voice_mins - (plan.included_voice_mins * cycles))
            excess_voice_cost = excess_voice_mins * plan.excess_voice_rate_per_min
        else:
            excess_voice_mins = 0
            excess_voice_cost = 0.0

        # 5. Excess SMS Calculation
        if plan.included_sms is not None:
            excess_sms_count = max(0, user.total_sms - (plan.included_sms * cycles))
            excess_sms_cost = excess_sms_count * plan.excess_sms_rate_per_msg
        else:
            excess_sms_count = 0
            excess_sms_cost = 0.0

        total_excess_cost = excess_data_cost + excess_voice_cost + excess_sms_cost
        pre_tax_total = pre_tax_base + total_excess_cost
        gst_amount = pre_tax_total * (plan.gst_pct / 100.0)
        total_horizon_cost = pre_tax_total + gst_amount
        effective_daily_cost = total_horizon_cost / user.evaluation_days

        # 6. Budget Constraint Check
        if total_horizon_cost > user.max_total_budget:
            reasons.append(
                f"Total cost ({total_horizon_cost:.2f}) exceeds budget ({user.max_total_budget:.2f})"
            )

        return PlanEvaluationResult(
            plan=plan,
            is_eligible=len(reasons) == 0,
            rejection_reasons=reasons,
            recharges_required=cycles,
            base_cost=round(pre_tax_base, 2),
            excess_data_gb=round(excess_data_gb, 2),
            excess_data_cost=round(excess_data_cost, 2),
            excess_voice_mins=excess_voice_mins,
            excess_voice_cost=round(excess_voice_cost, 2),
            excess_sms_count=excess_sms_count,
            excess_sms_cost=round(excess_sms_cost, 2),
            total_excess_cost=round(total_excess_cost, 2),
            gst_amount=round(gst_amount, 2),
            total_horizon_cost=round(total_horizon_cost, 2),
            effective_daily_cost=round(effective_daily_cost, 2),
        )

    def optimize(
        self, plans: List[TelecomPlan], user: UserConstraints
    ) -> List[PlanEvaluationResult]:
        """Evaluates all plans, ranks eligible options by lowest effective cost, and flags optimal."""
        if not plans:
            return []

        evaluations = [self.evaluate_plan(p, user) for p in plans]
        eligible = [e for e in evaluations if e.is_eligible]
        ineligible = [e for e in evaluations if not e.is_eligible]

        # Deterministic ranking: lowest effective daily cost -> lowest total cost -> longest validity
        eligible.sort(
            key=lambda e: (e.effective_daily_cost, e.total_horizon_cost, -e.plan.validity_days)
        )

        if eligible:
            eligible[0].is_optimal = True

        return eligible + ineligible


def print_comparison_table(results: List[PlanEvaluationResult]) -> None:
    """Renders an aligned CLI comparison report across all evaluated plans."""
    header = (
        f"{'PLAN NAME':<30} {'VAL':<5} {'CYC':<4} {'BASE':<8} {'EXCESS':<8} "
        f"{'GST':<7} {'TOTAL':<9} {'/DAY':<7} {'STATUS'}"
    )
    print(header)
    print("-" * 112)

    for r in results:
        label = f"{r.plan.provider} - {r.plan.plan_name}"
        if r.is_optimal:
            status = "MOST ECONOMICAL ELIGIBLE PLAN"
        elif r.is_eligible:
            status = "Eligible"
        else:
            status = f"Rejected: {'; '.join(r.rejection_reasons)}"

        print(
            f"{label:<30} {r.plan.validity_days:<5} {r.recharges_required:<4} "
            f"{r.base_cost:<8.2f} {r.total_excess_cost:<8.2f} {r.gst_amount:<7.2f} "
            f"{r.total_horizon_cost:<9.2f} {r.effective_daily_cost:<7.2f} {status}"
        )


# --- Example Execution ---
if __name__ == "__main__":
    available_plans = [
        TelecomPlan(
            plan_id="PLN-01",
            provider="Airtel",
            plan_name="Essential 28D (1.5GB/d)",
            base_price=299.0,
            validity_days=28,
            daily_data_gb=1.5,
            excess_data_rate_per_gb=10.0,
            includes_5g=False,
        ),
        TelecomPlan(
            plan_id="PLN-02",
            provider="Jio",
            plan_name="Monthly 30D (2GB/d)",
            base_price=349.0,
            validity_days=30,
            daily_data_gb=2.0,
            excess_data_rate_per_gb=10.0,
            includes_5g=True,
        ),
        TelecomPlan(
            plan_id="PLN-03",
            provider="Vi",
            plan_name="Super 28D (2.5GB/d)",
            base_price=379.0,
            validity_days=28,
            daily_data_gb=2.5,
            excess_data_rate_per_gb=9.0,
            includes_5g=True,
        ),
        TelecomPlan(
            plan_id="PLN-04",
            provider="BSNL",
            plan_name="Pooled 30D (45GB)",
            base_price=249.0,
            validity_days=30,
            pooled_data_gb=45.0,
            included_voice_mins=500,
            excess_data_rate_per_gb=8.0,
            excess_voice_rate_per_min=0.40,
            includes_5g=False,
        ),
        TelecomPlan(
            plan_id="PLN-05",
            provider="Jio",
            plan_name="Mini Pack 14D (2GB/d)",
            base_price=199.0,
            validity_days=14,
            daily_data_gb=2.0,
            includes_5g=True,
        ),
        TelecomPlan(
            plan_id="PLN-06",
            provider="Airtel",
            plan_name="Ultra 30D (3GB/d)",
            base_price=599.0,
            validity_days=30,
            daily_data_gb=3.0,
            includes_5g=True,
        ),
    ]

    user_profile = UserConstraints(
        avg_daily_data_gb=2.2,
        total_voice_mins=650,
        total_sms=80,
        evaluation_days=30,
        min_validity_days=28,
        max_total_budget=750.0,
        require_5g=True,
    )

    optimizer = TelecomPlanOptimizer()
    ranked_results = optimizer.optimize(available_plans, user_profile)

    print_comparison_table(ranked_results)
