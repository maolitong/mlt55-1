from typing import List, Optional, Dict
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, or_
from collections import defaultdict

from blood_allocation_module.models.statistics import (
    InventoryTurnover,
    ExpiryDiscardStat,
    BloodUsageRanking,
    BloodTypeDistribution,
)
from blood_inventory_module.models import BloodUnit, InventoryStatus
from blood_order_module.models import BloodOrder
from blood_dispatch_module.models import BloodDispatch, BloodReturn


class StatisticsService:
    @staticmethod
    def calculate_inventory_turnover(
        db: Session,
        period_type: str,
        start_date: datetime,
        end_date: datetime,
        component_type: Optional[str] = None,
    ) -> List[InventoryTurnover]:
        existing = db.query(InventoryTurnover).filter(
            and_(
                InventoryTurnover.period_type == period_type,
                InventoryTurnover.period_start >= start_date,
                InventoryTurnover.period_end <= end_date,
            )
        ).all()
        for stat in existing:
            db.delete(stat)
        db.commit()

        results = []
        abo_types = ["A", "B", "AB", "O"]
        rh_types = ["POSITIVE", "NEGATIVE"]

        for abo in abo_types:
            for rh in rh_types:
                query = db.query(BloodUnit).filter(
                    and_(
                        BloodUnit.abo_type == abo,
                        BloodUnit.rh_type == rh,
                    )
                )
                if component_type:
                    query = query.filter(BloodUnit.component_type == component_type)

                beginning = query.filter(BloodUnit.created_at < start_date).count()
                received = query.filter(
                    and_(
                        BloodUnit.created_at >= start_date,
                        BloodUnit.created_at < end_date,
                        BloodUnit.status != InventoryStatus.DISCARDED.value,
                    )
                ).count()

                dispatch_query = db.query(BloodDispatch).join(BloodUnit).filter(
                    and_(
                        BloodUnit.abo_type == abo,
                        BloodUnit.rh_type == rh,
                        BloodDispatch.issued_at >= start_date,
                        BloodDispatch.issued_at < end_date,
                    )
                )
                if component_type:
                    dispatch_query = dispatch_query.filter(BloodUnit.component_type == component_type)
                issued = dispatch_query.count()

                discarded_query = db.query(BloodUnit).filter(
                    and_(
                        BloodUnit.abo_type == abo,
                        BloodUnit.rh_type == rh,
                        BloodUnit.status == InventoryStatus.DISCARDED.value,
                        BloodUnit.updated_at >= start_date,
                        BloodUnit.updated_at < end_date,
                    )
                )
                if component_type:
                    discarded_query = discarded_query.filter(BloodUnit.component_type == component_type)
                discarded = discarded_query.count()

                ending = beginning + received - issued - discarded

                days_period = (end_date - start_date).days
                avg_daily = issued / days_period if days_period > 0 else 0
                turnover_rate = (issued / beginning) * 100 if beginning > 0 else 0
                days_of_inventory = ending / avg_daily if avg_daily > 0 else 0

                stat = InventoryTurnover(
                    period_type=period_type,
                    period_start=start_date,
                    period_end=end_date,
                    component_type=component_type,
                    abo_type=abo,
                    rh_type=rh,
                    beginning_inventory_units=beginning,
                    received_units=received,
                    issued_units=issued,
                    discarded_expired_units=discarded,
                    ending_inventory_units=max(0, ending),
                    turnover_rate=round(turnover_rate, 2),
                    average_daily_usage_ml=round(avg_daily * 200, 2),
                    days_of_inventory=round(days_of_inventory, 1),
                )
                db.add(stat)
                results.append(stat)

        db.commit()
        return results

    @staticmethod
    def get_inventory_turnover(
        db: Session,
        period_type: Optional[str] = None,
        component_type: Optional[str] = None,
        limit: int = 100,
    ) -> List[InventoryTurnover]:
        query = db.query(InventoryTurnover)
        if period_type:
            query = query.filter(InventoryTurnover.period_type == period_type)
        if component_type:
            query = query.filter(InventoryTurnover.component_type == component_type)
        return query.order_by(InventoryTurnover.period_end.desc()).limit(limit).all()

    @staticmethod
    def calculate_expiry_discard(
        db: Session,
        period_type: str,
        start_date: datetime,
        end_date: datetime,
    ) -> List[ExpiryDiscardStat]:
        existing = db.query(ExpiryDiscardStat).filter(
            and_(
                ExpiryDiscardStat.period_type == period_type,
                ExpiryDiscardStat.period_start >= start_date,
                ExpiryDiscardStat.period_end <= end_date,
            )
        ).all()
        for stat in existing:
            db.delete(stat)
        db.commit()

        results = []
        component_types = ["WHOLE_BLOOD", "RED_CELLS", "PLASMA", "PLATELETS"]

        for comp in component_types:
            expired_query = db.query(BloodUnit).filter(
                and_(
                    BloodUnit.component_type == comp,
                    BloodUnit.expiry_date < end_date,
                    BloodUnit.expiry_date >= start_date,
                    or_(
                        BloodUnit.status == InventoryStatus.EXPIRED.value,
                        BloodUnit.status == InventoryStatus.DISCARDED.value,
                    ),
                )
            )
            expired_units = expired_query.count()
            expired_ml = expired_query.with_entities(func.sum(BloodUnit.volume_ml)).scalar() or 0

            discarded_query = db.query(BloodUnit).filter(
                and_(
                    BloodUnit.component_type == comp,
                    BloodUnit.status == InventoryStatus.DISCARDED.value,
                    BloodUnit.updated_at >= start_date,
                    BloodUnit.updated_at < end_date,
                )
            )
            discarded_units = discarded_query.count()
            discarded_ml = discarded_query.with_entities(func.sum(BloodUnit.volume_ml)).scalar() or 0

            total_query = db.query(BloodUnit).filter(
                and_(
                    BloodUnit.component_type == comp,
                    BloodUnit.created_at >= start_date,
                    BloodUnit.created_at < end_date,
                )
            )
            total_units = total_query.count()

            loss_rate = (discarded_units / total_units * 100) if total_units > 0 else 0

            stat = ExpiryDiscardStat(
                period_type=period_type,
                period_start=start_date,
                period_end=end_date,
                component_type=comp,
                total_expired_units=expired_units,
                total_expired_ml=expired_ml,
                total_discarded_units=discarded_units,
                total_discarded_ml=discarded_ml,
                loss_rate_percentage=round(loss_rate, 2),
            )
            db.add(stat)
            results.append(stat)

        db.commit()
        return results

    @staticmethod
    def get_expiry_discard(
        db: Session,
        period_type: Optional[str] = None,
        limit: int = 100,
    ) -> List[ExpiryDiscardStat]:
        query = db.query(ExpiryDiscardStat)
        if period_type:
            query = query.filter(ExpiryDiscardStat.period_type == period_type)
        return query.order_by(ExpiryDiscardStat.period_end.desc()).limit(limit).all()

    @staticmethod
    def calculate_usage_ranking(
        db: Session,
        period_type: str,
        start_date: datetime,
        end_date: datetime,
        group_by: str = "department",
    ) -> List[BloodUsageRanking]:
        existing = db.query(BloodUsageRanking).filter(
            and_(
                BloodUsageRanking.period_type == period_type,
                BloodUsageRanking.period_start >= start_date,
                BloodUsageRanking.period_end <= end_date,
            )
        ).all()
        for stat in existing:
            db.delete(stat)
        db.commit()

        results = []

        query = db.query(
            func.max(getattr(BloodOrder, group_by)).label("group_key"),
            func.count(BloodOrder.id).label("order_count"),
            func.sum(BloodOrder.ordered_quantity_ml).label("requested_ml"),
            func.sum(BloodOrder.issued_quantity_ml).label("issued_ml"),
        ).filter(
            and_(
                BloodOrder.created_at >= start_date,
                BloodOrder.created_at < end_date,
            )
        ).group_by(getattr(BloodOrder, group_by)).all()

        for row in query:
            key = row.group_key or "Unknown"
            order_count = row.order_count or 0
            requested_ml = row.requested_ml or 0
            issued_ml = row.issued_ml or 0

            fulfillment_rate = (issued_ml / requested_ml * 100) if requested_ml > 0 else 100

            stat = BloodUsageRanking(
                period_type=period_type,
                period_start=start_date,
                period_end=end_date,
                **{group_by: key},
                total_orders=order_count,
                total_ml_requested=requested_ml,
                total_ml_issued=issued_ml,
                order_fulfillment_rate=round(fulfillment_rate, 2),
                ranking_score=round(issued_ml / 1000, 2),
            )
            db.add(stat)
            results.append(stat)

        results.sort(key=lambda x: x.ranking_score, reverse=True)
        db.commit()
        return results

    @staticmethod
    def get_usage_ranking(
        db: Session,
        period_type: Optional[str] = None,
        department: Optional[str] = None,
        limit: int = 100,
    ) -> List[BloodUsageRanking]:
        query = db.query(BloodUsageRanking)
        if period_type:
            query = query.filter(BloodUsageRanking.period_type == period_type)
        if department:
            query = query.filter(BloodUsageRanking.department == department)
        return query.order_by(BloodUsageRanking.ranking_score.desc()).limit(limit).all()

    @staticmethod
    def get_real_time_summary(db: Session) -> Dict:
        now = datetime.utcnow()

        total_inventory = db.query(func.count(BloodUnit.id)).filter(
            BloodUnit.status == InventoryStatus.AVAILABLE.value
        ).scalar() or 0

        total_inventory_ml = db.query(func.sum(BloodUnit.volume_ml)).filter(
            BloodUnit.status == InventoryStatus.AVAILABLE.value
        ).scalar() or 0

        expiring_7d = db.query(func.count(BloodUnit.id)).filter(
            and_(
                BloodUnit.status == InventoryStatus.AVAILABLE.value,
                BloodUnit.expiry_date <= now + timedelta(days=7),
                BloodUnit.expiry_date > now,
            )
        ).scalar() or 0

        pending_orders = db.query(func.count(BloodOrder.id)).filter(
            BloodOrder.status == "APPROVED"
        ).scalar() or 0

        allocated_orders = db.query(func.count(BloodOrder.id)).filter(
            BloodOrder.status == "ALLOCATED"
        ).scalar() or 0

        in_transit = db.query(func.count(BloodDispatch.id)).filter(
            BloodDispatch.status == "IN_TRANSIT"
        ).scalar() or 0

        today_issued = db.query(func.count(BloodDispatch.id)).filter(
            func.date(BloodDispatch.issued_at) == func.date(now)
        ).scalar() or 0

        pending_returns = db.query(func.count(BloodReturn.id)).filter(
            BloodReturn.status == "PENDING"
        ).scalar() or 0

        by_component = db.query(
            BloodUnit.component_type,
            func.count(BloodUnit.id).label("count"),
            func.sum(BloodUnit.volume_ml).label("volume"),
        ).filter(
            BloodUnit.status == InventoryStatus.AVAILABLE.value
        ).group_by(BloodUnit.component_type).all()

        by_abo = db.query(
            BloodUnit.abo_type,
            func.count(BloodUnit.id).label("count"),
        ).filter(
            BloodUnit.status == InventoryStatus.AVAILABLE.value
        ).group_by(BloodUnit.abo_type).all()

        return {
            "summary": {
                "total_inventory_units": total_inventory,
                "total_inventory_ml": round(total_inventory_ml, 0),
                "expiring_in_7_days": expiring_7d,
                "pending_orders": pending_orders,
                "allocated_orders": allocated_orders,
                "in_transit": in_transit,
                "today_issued": today_issued,
                "pending_returns": pending_returns,
            },
            "by_component": {row[0]: {"units": row[1], "ml": row[2] or 0} for row in by_component},
            "by_abo_type": {row[0]: row[1] for row in by_abo},
            "generated_at": now.isoformat(),
        }

    @staticmethod
    def calculate_blood_type_distribution(
        db: Session,
        period_type: str,
        start_date: datetime,
        end_date: datetime,
    ) -> List[BloodTypeDistribution]:
        existing = db.query(BloodTypeDistribution).filter(
            and_(
                BloodTypeDistribution.period_type == period_type,
                BloodTypeDistribution.period_start >= start_date,
                BloodTypeDistribution.period_end <= end_date,
            )
        ).all()
        for stat in existing:
            db.delete(stat)
        db.commit()

        results = []
        abo_types = ["A", "B", "AB", "O"]
        rh_types = ["POSITIVE", "NEGATIVE"]

        total_collected = db.query(func.count(BloodUnit.id)).filter(
            and_(
                BloodUnit.created_at >= start_date,
                BloodUnit.created_at < end_date,
            )
        ).scalar() or 0

        for abo in abo_types:
            for rh in rh_types:
                collected = db.query(func.count(BloodUnit.id)).filter(
                    and_(
                        BloodUnit.abo_type == abo,
                        BloodUnit.rh_type == rh,
                        BloodUnit.created_at >= start_date,
                        BloodUnit.created_at < end_date,
                    )
                ).scalar() or 0

                inventory = db.query(func.count(BloodUnit.id)).filter(
                    and_(
                        BloodUnit.abo_type == abo,
                        BloodUnit.rh_type == rh,
                        BloodUnit.status == InventoryStatus.AVAILABLE.value,
                    )
                ).scalar() or 0

                issued = db.query(func.count(BloodDispatch.id)).join(BloodUnit).filter(
                    and_(
                        BloodUnit.abo_type == abo,
                        BloodUnit.rh_type == rh,
                        BloodDispatch.issued_at >= start_date,
                        BloodDispatch.issued_at < end_date,
                    )
                ).scalar() or 0

                percentage = (collected / total_collected * 100) if total_collected > 0 else 0
                ratio = (inventory / issued) if issued > 0 else 0

                stat = BloodTypeDistribution(
                    period_type=period_type,
                    period_start=start_date,
                    period_end=end_date,
                    abo_type=abo,
                    rh_type=rh,
                    total_units_collected=collected,
                    inventory_units=inventory,
                    issued_units=issued,
                    percentage_of_total=round(percentage, 2),
                    supply_demand_ratio=round(ratio, 2),
                )
                db.add(stat)
                results.append(stat)

        db.commit()
        return results
