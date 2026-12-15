
from typing import Any

from app.services.lead_repository import lead_repository


class LeadCapture:
    ALLOWED_FIELDS = {
        "customer_name",
        "interested_service",
        "budget",
        "preferred_location",
        "contact_number",
        "requirements",
        "team_size",
        "daily_enquiries",
        "current_crm",
        "required_features",
        "expected_timeline",
        "lead_status",
    }

    LIST_FIELDS = {"requirements", "required_features"}

    NAME_PLACEHOLDERS = {
        "unknown",
        "unknown customer",
        "instagram customer",
    }

    def __init__(self):
        self.leads: dict[tuple[int, str], dict[str, Any]] = {}
        self._loaded_customers: set[tuple[int, str]] = set()

    def _validate_scope(self, customer_id: str, company_id: int):
        if not customer_id:
            raise ValueError("Customer ID is required.")

        if not isinstance(company_id, int) or company_id <= 0:
            raise ValueError("A valid company ID is required.")

    def _cache_key(self, customer_id: str, company_id: int):
        self._validate_scope(customer_id, company_id)
        return company_id, str(customer_id)

    def _default_lead(self, customer_id: str, company_id: int) -> dict:
        return {
            "company_id": company_id,
            "customer_id": customer_id,
            "customer_name": None,
            "interested_service": None,
            "budget": None,
            "preferred_location": None,
            "contact_number": None,
            "requirements": [],
            "team_size": None,
            "daily_enquiries": None,
            "current_crm": None,
            "required_features": [],
            "expected_timeline": None,
            "lead_status": "NEW",
        }

    def create_lead(self, customer_id: str, company_id: int) -> dict:
        key = self._cache_key(customer_id, company_id)

        if key not in self._loaded_customers:
            saved_lead = lead_repository.get_lead(
                customer_id,
                company_id,
            )

            if saved_lead:
                lead = self._default_lead(customer_id, company_id)
                lead.update(saved_lead)

                for field in self.LIST_FIELDS:
                    value = lead.get(field)

                    if value is None:
                        lead[field] = []
                    elif isinstance(value, str):
                        lead[field] = [value] if value.strip() else []

                self.leads[key] = lead
            else:
                self.leads[key] = self._default_lead(
                    customer_id,
                    company_id,
                )

            self._loaded_customers.add(key)

        return self.leads[key]

    def get_lead(self, customer_id: str, company_id: int) -> dict:
        return self.create_lead(customer_id, company_id)

    def _merge_list(self, existing: list, value: Any) -> list:
        new_items = value if isinstance(value, list) else [value]
        result = list(existing or [])

        for item in new_items:
            if item is None:
                continue

            item = str(item).strip()

            if item and item not in result:
                result.append(item)

        return result

    def _apply_field(self, lead: dict, field: str, value: Any) -> None:
        if field not in self.ALLOWED_FIELDS:
            raise ValueError(f"Invalid lead field: {field}")

        if value is None or value == "":
            return

        if field in self.LIST_FIELDS:
            lead[field] = self._merge_list(
                lead.get(field, []),
                value,
            )
            return

        if field in {"team_size", "daily_enquiries"}:
            if isinstance(value, bool):
                raise ValueError(
                    f"{field} must be a non-negative integer."
                )

            try:
                value = int(value)
            except (TypeError, ValueError):
                raise ValueError(
                    f"{field} must be a non-negative integer."
                )

            if value < 0:
                raise ValueError(
                    f"{field} must be a non-negative integer."
                )

        if field == "lead_status":
            value = str(value).upper()

        lead[field] = value

    def _save(self, lead: dict, company_id: int) -> dict:
        lead_repository.save_lead(lead, company_id)
        return lead

    def update_customer_name_if_missing(
        self,
        customer_id: str,
        customer_name: str,
        company_id: int,
    ) -> dict:
        if not isinstance(customer_name, str):
            return self.get_lead(customer_id, company_id)

        cleaned_name = " ".join(customer_name.split()).strip()

        if not cleaned_name:
            return self.get_lead(customer_id, company_id)

        lead = self.get_lead(customer_id, company_id)
        existing_name = lead.get("customer_name")

        if existing_name and str(existing_name).strip():
            normalized_existing = str(existing_name).strip().casefold()

            is_placeholder = (
                normalized_existing in self.NAME_PLACEHOLDERS
                or normalized_existing == str(customer_id).strip().casefold()
            )

            if not is_placeholder:
                return lead

        self._apply_field(lead, "customer_name", cleaned_name)
        return self._save(lead, company_id)

    def update_lead(
        self,
        customer_id: str,
        field: str,
        value: Any,
        company_id: int,
    ) -> dict:
        lead = self.get_lead(customer_id, company_id)
        self._apply_field(lead, field, value)
        return self._save(lead, company_id)

    def update_lead_details(
        self,
        customer_id: str,
        details: dict[str, Any],
        company_id: int,
    ) -> dict:
        if not isinstance(details, dict):
            raise ValueError("Lead details must be a dictionary.")

        lead = self.get_lead(customer_id, company_id)

        for field, value in details.items():
            if field in self.ALLOWED_FIELDS:
                self._apply_field(lead, field, value)

        return self._save(lead, company_id)

    def get_all_leads(self, company_id: int) -> list[dict]:
        if not isinstance(company_id, int) or company_id <= 0:
            raise ValueError("A valid company ID is required.")

        return lead_repository.get_all_leads(company_id)


lead_capture = LeadCapture()
