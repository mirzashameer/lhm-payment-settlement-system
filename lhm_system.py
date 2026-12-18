from abc import ABC, abstractmethod
from datetime import date, datetime
import unittest


class OCLViolationError(Exception):
    pass


def check_ocl(condition, rule_name, message):
    if not condition:
        raise OCLViolationError(f"{rule_name}: {message}")


class InsurancePolicy:
    def __init__(self, policy_number, insurer_code, coverage_ratio, deductible_amount, is_valid=True):
        self.policy_number = policy_number
        self.insurer_code = insurer_code
        self.coverage_ratio = coverage_ratio
        self.deductible_amount = deductible_amount
        self.is_valid = is_valid


class Client:
    def __init__(self, client_id, full_name, contact_details):
        self.__client_id = client_id
        self.__full_name = full_name
        self.__contact_details = contact_details
        self.__history = []
        self.__active_policies = []

    def get_client_id(self):
        return self.__client_id

    def get_full_name(self):
        return self.__full_name

    def add_history(self, record):
        self.__history.append(record)

    def get_client_history(self):
        return ", ".join(self.__history)

    def add_policy(self, policy):
        self.__active_policies.append(policy)

    def get_active_policies(self):
        return self.__active_policies


class Practitioner:
    def __init__(self, staff_id, full_name, specialization):
        self.__staff_id = staff_id
        self.__full_name = full_name
        self.__specialization = specialization
        self.__signed_treatments = []

    def sign_off_treatment(self, treatment_id):
        if treatment_id not in self.__signed_treatments:
            self.__signed_treatments.append(treatment_id)
        return True


class TreatmentItem(ABC):
    def __init__(self, item_id, description, base_fee):
        check_ocl(base_fee > 0, "PositiveBaseFee", "Base fee must be greater than 0")
        self._item_id = item_id
        self._description = description
        self._base_fee = base_fee

    @abstractmethod
    def calculate_item_cost(self):
        pass

    @abstractmethod
    def get_duration_minutes(self):
        pass


class OperationAndVaccination(TreatmentItem):
    def __init__(self, item_id, description, base_fee, complexity_level, surgeon_fee):
        super().__init__(item_id, description, base_fee)
        check_ocl(1 <= complexity_level <= 5, "ValidComplexityLevel", "Complexity must be 1 to 5")
        self.__complexity_level = complexity_level
        self.__surgeon_fee = surgeon_fee

    def calculate_item_cost(self):
        extra = self._base_fee * 0.10 * (self.__complexity_level - 1)
        return round(self._base_fee + extra + self.__surgeon_fee, 2)

    def get_duration_minutes(self):
        return 60 * self.__complexity_level


class ConsultationCheckup(TreatmentItem):
    def __init__(self, item_id, description, base_fee, practitioner_id, duration_minutes):
        super().__init__(item_id, description, base_fee)
        self.__practitioner_id = practitioner_id
        self.__duration_minutes = duration_minutes

    def calculate_item_cost(self):
        if self.__duration_minutes > 30:
            extra_blocks = (self.__duration_minutes - 30) // 15
            return round(self._base_fee + (extra_blocks * 25.0), 2)
        return round(self._base_fee, 2)

    def get_duration_minutes(self):
        return self.__duration_minutes


class MedicationPrescription(TreatmentItem):
    def __init__(self, item_id, description, base_fee, is_repeatable, dosage, packs=1):
        super().__init__(item_id, description, base_fee)
        self.__is_repeatable = is_repeatable
        self.__dosage = dosage
        self.__packs = packs

    def calculate_item_cost(self):
        return round(self._base_fee * self.__packs, 2)

    def get_duration_minutes(self):
        return 10


class ExternalHospitalService(TreatmentItem):
    def __init__(self, item_id, description, base_fee, provider_id, external_surcharge):
        super().__init__(item_id, description, base_fee)
        check_ocl(external_surcharge >= 0, "NonNegativeSurcharge", "Surcharge cannot be negative")
        self.__provider_id = provider_id
        self.__external_surcharge = external_surcharge

    def get_provider_id(self):
        return self.__provider_id

    def get_external_surcharge(self):
        return self.__external_surcharge

    def calculate_item_cost(self):
        return round(self._base_fee, 2)

    def get_duration_minutes(self):
        return 90


class TreatmentCourse:
    def __init__(self, treatment_id, client, practitioner, start_date, items, status="ACTIVE"):
        self.__treatment_id = treatment_id
        self.__client = client
        self.__practitioner = practitioner
        self.__start_date = start_date
        self.__status = status
        self.__items = list(items)
        self.__payments = []
        self.__restart_surcharge = 0.0
        self.__final_cost = 0.0
        self.check_invariants()

    def check_invariants(self):
        check_ocl(len(self.__items) >= 1, "MinimumOneTreatmentItem", "Course needs at least 1 item")
        check_ocl(
            all(item.calculate_item_cost() > 0 for item in self.__items),
            "PositiveItemFees",
            "All treatment items must cost more than 0",
        )

    def get_treatment_id(self):
        return self.__treatment_id

    def get_client(self):
        return self.__client

    def get_status(self):
        return self.__status

    def get_final_cost(self):
        return self.__final_cost

    def get_items(self):
        return self.__items

    def get_payments(self):
        return self.__payments

    def add_treatment_item(self, item):
        self.__items.append(item)
        self.check_invariants()

    def suspend_course(self):
        self.__status = "SUSPENDED"

    def restart_course(self, admin_fee):
        check_ocl(
            self.__status in ["SUSPENDED", "CANCELLED"] and admin_fee > 0,
            "ValidRestartState",
            "Course must be SUSPENDED or CANCELLED and admin fee must be > 0",
        )
        self.__status = "ACTIVE"
        self.__restart_surcharge = round(admin_fee, 2)
        check_ocl(
            self.__status == "ACTIVE" and self.__restart_surcharge == round(admin_fee, 2),
            "CourseReactivatedWithFee",
            "Course restart post-condition failed",
        )
        return True

    def calculate_base_cost(self):
        self.check_invariants()
        total = sum(item.calculate_item_cost() for item in self.__items)
        return round(total + self.__restart_surcharge, 2)

    def calculate_external_surcharges(self, provider_id=None):
        surcharge = 0.0
        for item in self.__items:
            if isinstance(item, ExternalHospitalService):
                if provider_id is None or item.get_provider_id() == provider_id:
                    surcharge += item.get_external_surcharge()
        return round(surcharge, 2)

    def add_payment(self, payment):
        self.__payments.append(payment)

    def record_final_cost(self, cost):
        self.__final_cost = round(cost, 2)
        self.__status = "COMPLETED"


class PaymentGatewayImplementor(ABC):
    @abstractmethod
    def process_transaction(self, auth_id, amount):
        pass

    @abstractmethod
    def query_service_health(self):
        pass


class DirectCardGateway(PaymentGatewayImplementor):
    def __init__(self, merchant_terminal_id, stripe_api_key, fail_attempts=0):
        self.__merchant_terminal_id = merchant_terminal_id
        self.__stripe_api_key = stripe_api_key
        self.__fail_attempts = fail_attempts
        self.attempts = 0

    def query_service_health(self):
        return bool(self.__merchant_terminal_id and self.__stripe_api_key)

    def process_transaction(self, auth_id, amount):
        self.attempts += 1
        if self.__fail_attempts > 0:
            self.__fail_attempts -= 1
            return False
        return amount > 0 and self.query_service_health()


class CashDeskImplementor(PaymentGatewayImplementor):
    def __init__(self, register_drawer_id, receptionist_staff_id):
        self.__register_drawer_id = register_drawer_id
        self.__receptionist_staff_id = receptionist_staff_id
        self.__receipt_number = ""

    def query_service_health(self):
        return bool(self.__register_drawer_id and self.__receptionist_staff_id)

    def record_physical_receipt(self, amount):
        self.__receipt_number = f"REC-{int(amount * 100)}"
        return self.__receipt_number

    def process_transaction(self, auth_id, amount):
        if amount <= 0 or not self.query_service_health():
            return False
        self.record_physical_receipt(amount)
        return True


class InsurerAPIGateway(PaymentGatewayImplementor):
    def __init__(self, clearinghouse_endpoint, edi_protocol_version, online=True):
        self.__clearinghouse_endpoint = clearinghouse_endpoint
        self.__edi_protocol_version = edi_protocol_version
        self.__online = online

    def set_online(self, status):
        self.__online = status

    def query_service_health(self):
        return self.__online and self.__clearinghouse_endpoint.startswith("https://")

    def process_transaction(self, auth_id, amount):
        return self.query_service_health() and amount >= 0


class PaymentMethod(ABC):
    def __init__(self, transaction_id, amount):
        self._transaction_id = transaction_id
        self._amount = round(amount, 2)

    def get_amount(self):
        return self._amount

    @abstractmethod
    def execute_payment(self, treatment_id):
        pass


class TreatmentPayment(PaymentMethod, ABC):
    def __init__(self, transaction_id, treatment_id, base_amount, implementor=None):
        super().__init__(transaction_id, base_amount)
        self._treatment_id = treatment_id
        self._base_amount = round(base_amount, 2)
        self._implementor = implementor

    def set_gateway(self, imp):
        self._implementor = imp

    def get_gateway(self):
        return self._implementor

    @abstractmethod
    def calculate_final_payable(self):
        pass


class DirectClientPayment(TreatmentPayment):
    def __init__(self, transaction_id, treatment_id, base_amount, direct_discount_rate=0.0, implementor=None):
        super().__init__(transaction_id, treatment_id, base_amount, implementor)
        check_ocl(0.0 <= direct_discount_rate <= 0.50, "ValidSelfPayDiscountRange", "Discount must be 0% to 50%")
        self._direct_discount_rate = direct_discount_rate
        self._amount = self.calculate_final_payable()

    def calculate_final_payable(self):
        return round(self._base_amount * (1.0 - self._direct_discount_rate), 2)

    def execute_payment(self, treatment_id):
        check_ocl(self._implementor is not None, "BridgeImplementorBound", "Gateway implementor is missing")
        self._amount = self.calculate_final_payable()
        return self._implementor.process_transaction(self._transaction_id, self._amount)


class CardPayment(DirectClientPayment):
    def __init__(self, transaction_id, treatment_id, base_amount, card_last_four, card_network, implementor, direct_discount_rate=0.0):
        super().__init__(transaction_id, treatment_id, base_amount, direct_discount_rate, implementor)
        self.__card_last_four = card_last_four
        self.__card_network = card_network
        self.__auth_code = None

    def get_auth_code(self):
        return self.__auth_code

    def execute_payment(self, treatment_id):
        check_ocl(self._implementor is not None, "BridgeImplementorBound", "Card gateway is missing")
        self._amount = self.calculate_final_payable()
        for attempt in range(3):
            if self._implementor.process_transaction(self._transaction_id, self._amount):
                self.__auth_code = f"AUTH-{self.__card_last_four}-{attempt + 1}"
                return True
        return False


class CashPayment(DirectClientPayment):
    def __init__(self, transaction_id, treatment_id, base_amount, cash_tendered, implementor, direct_discount_rate=0.0):
        super().__init__(transaction_id, treatment_id, base_amount, direct_discount_rate, implementor)
        self.__cash_tendered = round(cash_tendered, 2)
        self.__change_given = 0.0
        self.__receipt_number = ""

    def get_change_given(self):
        return self.__change_given

    def execute_payment(self, treatment_id):
        self._amount = self.calculate_final_payable()
        check_ocl(
            self.__cash_tendered >= self._amount,
            "SufficientCashTendered",
            "Cash tendered is less than payable amount",
        )
        check_ocl(self._implementor is not None, "BridgeImplementorBound", "Cash desk gateway is missing")
        if self._implementor.process_transaction(self._transaction_id, self._amount):
            self.__change_given = round(self.__cash_tendered - self._amount, 2)
            self.__receipt_number = f"CSH-{self._transaction_id}"
            check_ocl(
                self.__change_given == round(self.__cash_tendered - self._amount, 2),
                "ExactChangeCalculated",
                "Change calculation mismatch",
            )
            return True
        return False


class InsuranceClaimPayment(TreatmentPayment):
    def __init__(self, transaction_id, treatment_id, base_amount, course, policy_number, insurer_code, deductible_amount, implementor, surcharge_rate=0.0):
        super().__init__(transaction_id, treatment_id, base_amount, implementor)
        check_ocl(
            len(policy_number.strip()) > 0 and deductible_amount >= 0 and implementor is not None,
            "ValidInsuranceAttributesAndBridge",
            "Invalid policy number, deductible, or missing gateway",
        )
        self.__course = course
        self.__policy_number = policy_number
        self.__insurer_code = insurer_code
        self.__deductible_amount = round(deductible_amount, 2)
        self.__surcharge_rate = surcharge_rate
        self.__insurer_covered = 0.0
        self.__co_pay_due = 0.0

    def get_insurer_covered(self):
        return self.__insurer_covered

    def get_co_pay_due(self):
        return self.__co_pay_due

    def calculate_final_payable(self):
        return round(self._base_amount * (1.0 + self.__surcharge_rate), 2)

    def verify_policy_pre_auth(self):
        policies = self.__course.get_client().get_active_policies()
        matched = [p for p in policies if p.policy_number == self.__policy_number]
        check_ocl(
            len(matched) > 0,
            "ClientOwnsMatchingPolicy",
            f"Client does not own policy {self.__policy_number}",
        )
        policy = matched[0]
        if not policy.is_valid or not self._implementor.query_service_health():
            return False
        total = self.calculate_final_payable()
        eligible = max(0.0, total - self.__deductible_amount)
        self.__insurer_covered = round(eligible * policy.coverage_ratio, 2)
        self.__co_pay_due = round(total - self.__insurer_covered, 2)
        self._amount = self.__insurer_covered
        return True

    def execute_payment(self, treatment_id):
        if not self.verify_policy_pre_auth():
            return False
        return self._implementor.process_transaction(self._transaction_id, self.__insurer_covered)


class TreatmentManagementComponent:
    def __init__(self):
        self.__courses = {}
        self.__clients = {}

    def register_client(self, client):
        self.__clients[client.get_client_id()] = client

    def register_course(self, course):
        course.check_invariants()
        self.__courses[course.get_treatment_id()] = course

    def get_treatment_course(self, treatment_id):
        return self.__courses.get(treatment_id)

    def list_all_courses(self):
        return list(self.__courses.values())

    def get_registered_clients(self):
        return list(self.__clients.values())


class AuditLoggingComponent:
    def __init__(self):
        self.__logs = []

    def log_event(self, event_type, treatment_id, details):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.__logs.append(f"[{timestamp}] {treatment_id} - {event_type}: {details}")

    def get_logs(self):
        return self.__logs


class BridgeGatewayPoolComponent:
    def __init__(self):
        self.card_gateway = DirectCardGateway("TERM-LON-01", "api_key_lhm_01")
        self.cash_gateway = CashDeskImplementor("DRAWER-01", "STAFF-105")
        self.insurer_gateway = InsurerAPIGateway("https://api.uk-insurers.org/claims", "EDI-5010")

    def get_gateway(self, payment_type):
        if payment_type == "CARD":
            return self.card_gateway
        if payment_type == "CASH":
            return self.cash_gateway
        if payment_type == "INSURANCE":
            return self.insurer_gateway
        raise ValueError("Unknown payment gateway type")


class PaymentsSystemController:
    def __init__(self, treatment_component, audit_component, gateway_pool):
        self.__treatment_component = treatment_component
        self.__audit_component = audit_component
        self.__gateway_pool = gateway_pool

    def calculate_total_cost(self, treatment_id):
        course = self.__treatment_component.get_treatment_course(treatment_id)
        check_ocl(course is not None, "CourseExists", "Treatment course not found")
        return round(course.calculate_base_cost() + course.calculate_external_surcharges(), 2)

    def apply_external_surcharges(self, treatment_id, provider_id):
        course = self.__treatment_component.get_treatment_course(treatment_id)
        check_ocl(course is not None, "CourseExists", "Treatment course not found")
        return round(course.calculate_base_cost() + course.calculate_external_surcharges(provider_id), 2)

    def verify_insurance_coverage(self, policy_id, treatment_id):
        course = self.__treatment_component.get_treatment_course(treatment_id)
        if course is None:
            return False
        total = self.calculate_total_cost(treatment_id)
        policies = course.get_client().get_active_policies()
        matched = [p for p in policies if p.policy_number == policy_id]
        deductible = matched[0].deductible_amount if matched else 0.0
        insurer_code = matched[0].insurer_code if matched else "UNKNOWN"
        claim = InsuranceClaimPayment(
            f"PRE-{treatment_id}",
            treatment_id,
            total,
            course,
            policy_id,
            insurer_code,
            deductible,
            self.__gateway_pool.get_gateway("INSURANCE"),
        )
        return claim.verify_policy_pre_auth()

    def process_payment(
        self,
        treatment_id,
        payment_type_id,
        policy_number=None,
        cash_tendered=0.0,
        card_last_four="4242",
        card_network="VISA",
        direct_discount_rate=0.0,
    ):
        course = self.__treatment_component.get_treatment_course(treatment_id)
        clients = self.__treatment_component.get_registered_clients()

        check_ocl(
            course is not None
            and course.get_client() in clients
            and len(course.get_items()) >= 1
            and course.get_status() != "COMPLETED"
            and payment_type_id in ["CARD", "CASH", "INSURANCE"],
            "ValidCourseAndRegisteredClient",
            "Pre-condition failed for processPayment",
        )

        total_cost = self.calculate_total_cost(treatment_id)

        if payment_type_id == "INSURANCE":
            policies = course.get_client().get_active_policies()
            matched = [p for p in policies if p.policy_number == (policy_number or "")]
            insurer_code = matched[0].insurer_code if matched else "UNKNOWN"
            deductible = matched[0].deductible_amount if matched else 0.0

            claim = InsuranceClaimPayment(
                f"INS-{treatment_id}",
                treatment_id,
                total_cost,
                course,
                policy_number or "",
                insurer_code,
                deductible,
                self.__gateway_pool.get_gateway("INSURANCE"),
            )

            if claim.execute_payment(treatment_id):
                course.add_payment(claim)
                self.__audit_component.log_event(
                    "INSURANCE_APPROVED",
                    treatment_id,
                    f"Covered: GBP {claim.get_insurer_covered():.2f}, Co-pay: GBP {claim.get_co_pay_due():.2f}",
                )
                if claim.get_co_pay_due() > 0:
                    copay = CardPayment(
                        f"COPAY-{treatment_id}",
                        treatment_id,
                        claim.get_co_pay_due(),
                        card_last_four,
                        card_network,
                        self.__gateway_pool.get_gateway("CARD"),
                    )
                    if not copay.execute_payment(treatment_id):
                        return False
                    course.add_payment(copay)
                    self.__audit_component.log_event(
                        "COPAY_PAID",
                        treatment_id,
                        f"Co-pay GBP {copay.get_amount():.2f} paid by {card_network}",
                    )
                course.record_final_cost(total_cost)
            else:
                self.__audit_component.log_event(
                    "INSURANCE_REJECTED",
                    treatment_id,
                    f"Policy {policy_number} failed; switching to Card fallback",
                )
                fallback = CardPayment(
                    f"FBK-{treatment_id}",
                    treatment_id,
                    total_cost,
                    card_last_four,
                    card_network,
                    self.__gateway_pool.get_gateway("CARD"),
                )
                if not fallback.execute_payment(treatment_id):
                    return False
                course.add_payment(fallback)
                course.record_final_cost(fallback.get_amount())
                self.__audit_component.log_event(
                    "FALLBACK_CARD_PAID",
                    treatment_id,
                    f"Full balance GBP {fallback.get_amount():.2f} paid by Card",
                )

        elif payment_type_id == "CARD":
            card = CardPayment(
                f"CRD-{treatment_id}",
                treatment_id,
                total_cost,
                card_last_four,
                card_network,
                self.__gateway_pool.get_gateway("CARD"),
                direct_discount_rate,
            )
            if not card.execute_payment(treatment_id):
                return False
            course.add_payment(card)
            course.record_final_cost(card.get_amount())
            self.__audit_component.log_event(
                "CARD_PAID",
                treatment_id,
                f"Paid GBP {card.get_amount():.2f} ({card.get_auth_code()})",
            )

        elif payment_type_id == "CASH":
            cash = CashPayment(
                f"CSH-{treatment_id}",
                treatment_id,
                total_cost,
                cash_tendered,
                self.__gateway_pool.get_gateway("CASH"),
                direct_discount_rate,
            )
            if not cash.execute_payment(treatment_id):
                return False
            course.add_payment(cash)
            course.record_final_cost(cash.get_amount())
            self.__audit_component.log_event(
                "CASH_PAID",
                treatment_id,
                f"Paid GBP {cash.get_amount():.2f}, Change GBP {cash.get_change_given():.2f}",
            )

        check_ocl(
            course.get_status() == "COMPLETED"
            and course.get_final_cost() >= round(course.calculate_base_cost() * (1.0 - direct_discount_rate), 2)
            and len(course.get_payments()) >= 1,
            "SettlementCompletedAndRecorded",
            "Post-condition failed after payment",
        )
        return True


def create_seed_data():
    treatment_comp = TreatmentManagementComponent()
    audit_comp = AuditLoggingComponent()
    gateway_pool = BridgeGatewayPoolComponent()
    controller = PaymentsSystemController(treatment_comp, audit_comp, gateway_pool)

    dr_hart = Practitioner("PRAC-101", "Dr. Eleanor Hart", "Cardiology")
    dr_patel = Practitioner("PRAC-102", "Dr. Aarav Patel", "General Medicine")

    c1 = Client("CL-001", "Arthur Pendelton", "arthur@example.co.uk")
    c1.add_policy(InsurancePolicy("BUPA-88412", "BUPA", 0.80, 100.0, True))
    treatment_comp.register_client(c1)

    tc1 = TreatmentCourse(
        "TC-001",
        c1,
        dr_hart,
        date(2026, 11, 10),
        [
            ConsultationCheckup("ITM-01", "Cardiology Consultation", 150.0, "PRAC-101", 45),
            OperationAndVaccination("ITM-02", "Valve Repair Surgery", 1200.0, 3, 600.0),
            ExternalHospitalService("ITM-03", "Partner Cardiac MRI", 400.0, "EXT-HOSP-1", 75.0),
            MedicationPrescription("ITM-04", "Anticoagulant Medication", 45.0, True, "5mg daily", 2),
        ],
    )
    dr_hart.sign_off_treatment("TC-001")
    treatment_comp.register_course(tc1)

    c2 = Client("CL-002", "Sophia Al-Mansoori", "sophia@example.co.uk")
    treatment_comp.register_client(c2)

    tc2 = TreatmentCourse(
        "TC-002",
        c2,
        dr_patel,
        date(2026, 11, 15),
        [
            ConsultationCheckup("ITM-05", "General Checkup", 120.0, "PRAC-102", 30),
            OperationAndVaccination("ITM-06", "Yellow Fever Vaccination", 80.0, 1, 20.0),
        ],
    )
    treatment_comp.register_course(tc2)

    c3 = Client("CL-003", "Liam O'Connor", "liam@example.co.uk")
    c3.add_policy(InsurancePolicy("AXA-11904", "AXA", 0.90, 50.0, False))
    treatment_comp.register_client(c3)

    tc3 = TreatmentCourse(
        "TC-003",
        c3,
        dr_patel,
        date(2026, 11, 18),
        [
            ConsultationCheckup("ITM-07", "Orthopaedic Follow-Up", 140.0, "PRAC-102", 30),
            MedicationPrescription("ITM-08", "Pain Relief Gel", 35.0, False, "Apply twice daily"),
        ],
    )
    treatment_comp.register_course(tc3)

    return treatment_comp, audit_comp, gateway_pool, controller


class TestLHMSystem(unittest.TestCase):
    def setUp(self):
        self.treatment_comp, self.audit_comp, self.gateway_pool, self.controller = create_seed_data()

    def test_01_polymorphic_item_costs(self):
        consult = ConsultationCheckup("T-01", "Checkup", 100.0, "PRAC-1", 60)
        surgery = OperationAndVaccination("T-02", "Surgery", 500.0, 3, 200.0)
        meds = MedicationPrescription("T-03", "Tablets", 25.0, True, "1 daily", 3)
        ext = ExternalHospitalService("T-04", "External Lab", 150.0, "EXT-1", 40.0)

        self.assertEqual(consult.calculate_item_cost(), 150.0)
        self.assertEqual(surgery.calculate_item_cost(), 800.0)
        self.assertEqual(meds.calculate_item_cost(), 75.0)
        self.assertEqual(ext.calculate_item_cost(), 150.0)

    def test_02_ocl_minimum_one_treatment_item(self):
        client = Client("CL-99", "Test Patient", "test@lhm.co.uk")
        prac = Practitioner("PRAC-99", "Dr. Smith", "General")
        with self.assertRaises(OCLViolationError):
            TreatmentCourse("TC-EMPTY", client, prac, date(2026, 11, 20), [])

    def test_03_ocl_positive_item_fee(self):
        with self.assertRaises(OCLViolationError):
            ConsultationCheckup("T-ZERO", "Invalid Item", 0.0, "PRAC-1", 30)

    def test_04_ocl_restart_suspended_course_fee(self):
        tc2 = self.treatment_comp.get_treatment_course("TC-002")
        with self.assertRaises(OCLViolationError):
            tc2.restart_course(25.0)

        tc2.suspend_course()
        self.assertTrue(tc2.restart_course(25.0))
        self.assertEqual(tc2.get_status(), "ACTIVE")
        self.assertEqual(tc2.calculate_base_cost(), 245.0)

    def test_05_insurance_claim_with_copay_and_external_surcharge(self):
        tc1 = self.treatment_comp.get_treatment_course("TC-001")
        self.assertEqual(self.controller.calculate_total_cost("TC-001"), 2780.0)

        result = self.controller.process_payment(
            "TC-001", "INSURANCE", policy_number="BUPA-88412", card_last_four="8819"
        )
        self.assertTrue(result)
        self.assertEqual(tc1.get_status(), "COMPLETED")
        self.assertEqual(len(tc1.get_payments()), 2)
        self.assertEqual(tc1.get_payments()[0].get_insurer_covered(), 2144.0)
        self.assertEqual(tc1.get_payments()[1].get_amount(), 636.0)

    def test_06_insurance_rejection_fallback_to_card(self):
        tc3 = self.treatment_comp.get_treatment_course("TC-003")
        result = self.controller.process_payment(
            "TC-003", "INSURANCE", policy_number="AXA-11904", card_last_four="1024"
        )
        self.assertTrue(result)
        self.assertEqual(tc3.get_status(), "COMPLETED")
        self.assertEqual(tc3.get_final_cost(), 175.0)
        self.assertIsInstance(tc3.get_payments()[0], CardPayment)

    def test_07_ocl_unowned_insurance_policy_raises_error(self):
        with self.assertRaises(OCLViolationError):
            self.controller.process_payment("TC-001", "INSURANCE", policy_number="FAKE-99999")

    def test_08_ocl_cash_sufficient_tendered_and_change(self):
        with self.assertRaises(OCLViolationError):
            self.controller.process_payment("TC-002", "CASH", cash_tendered=100.0)

        result = self.controller.process_payment(
            "TC-002", "CASH", cash_tendered=250.0, direct_discount_rate=0.10
        )
        tc2 = self.treatment_comp.get_treatment_course("TC-002")
        self.assertTrue(result)
        self.assertEqual(tc2.get_payments()[0].get_change_given(), 52.0)

    def test_09_card_gateway_retry_loop(self):
        flaky_gateway = DirectCardGateway("TERM-02", "key_test", fail_attempts=2)
        card = CardPayment("TXN-RETRY", "TC-002", 220.0, "5555", "MASTERCARD", flaky_gateway)
        self.assertTrue(card.execute_payment("TC-002"))
        self.assertEqual(flaky_gateway.attempts, 3)

    def test_10_bridge_pattern_runtime_gateway_swap(self):
        card_gw = DirectCardGateway("TERM-01", "key_1")
        cash_gw = CashDeskImplementor("DRAWER-02", "STAFF-202")
        payment = CardPayment("TXN-BRG", "TC-002", 150.0, "1111", "VISA", card_gw)

        self.assertIs(payment.get_gateway(), card_gw)
        payment.set_gateway(cash_gw)
        self.assertIs(payment.get_gateway(), cash_gw)
        self.assertTrue(payment.execute_payment("TC-002"))

    def test_11_ocl_prevent_double_payment_on_completed_course(self):
        self.controller.process_payment("TC-002", "CASH", cash_tendered=220.0)
        with self.assertRaises(OCLViolationError):
            self.controller.process_payment("TC-002", "CARD")


def run_demo():
    treatment_comp, audit_comp, gateway_pool, controller = create_seed_data()

    print("--- LHM Payment & Insurance Settlement System ---")

    res1 = controller.process_payment("TC-001", "INSURANCE", policy_number="BUPA-88412", card_last_four="8819")
    tc1 = treatment_comp.get_treatment_course("TC-001")
    print(f"TC-001 (Insurance + Co-Pay): Success={res1}, Status={tc1.get_status()}, Final Cost=GBP {tc1.get_final_cost():.2f}")

    res2 = controller.process_payment("TC-002", "CASH", cash_tendered=250.0, direct_discount_rate=0.10)
    tc2 = treatment_comp.get_treatment_course("TC-002")
    print(f"TC-002 (Cash + 10% Discount): Success={res2}, Status={tc2.get_status()}, Final Paid=GBP {tc2.get_final_cost():.2f}")

    res3 = controller.process_payment("TC-003", "INSURANCE", policy_number="AXA-11904", card_last_four="1024")
    tc3 = treatment_comp.get_treatment_course("TC-003")
    print(f"TC-003 (Invalid Insurance Fallback): Success={res3}, Status={tc3.get_status()}, Final Cost=GBP {tc3.get_final_cost():.2f}")

    print("\n--- Audit Logs ---")
    for log in audit_comp.get_logs():
        print(log)


if __name__ == "__main__":
    run_demo()
    print("\n--- Running Automated Unit Tests ---")
    unittest.main(verbosity=2)
