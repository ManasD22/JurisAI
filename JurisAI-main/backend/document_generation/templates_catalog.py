"""
Catalog of smart legal-document templates for JurisAI.
Expanded to cover all 10 document types required for the final year project.
"""

SUPPORTED_LANGUAGES = ["English", "Hindi", "Marathi", "Gujarati", "Tamil"]

CATEGORIES = [
    "All Categories",
    "Corporate",
    "Real Estate",
    "Employment",
    "Personal",
    "Legal Notices",
]

DEPARTMENTS = [
    {"key": "education", "name": "Education", "description": "Staffing contracts, student waivers, and institutional compliance.", "template_count": 12},
    {"key": "health", "name": "Health", "description": "Patient consent and medical provider agreements.", "template_count": 8},
    {"key": "finance", "name": "Finance", "description": "Loan documents, investment terms, and financial risk disclosures.", "template_count": 15},
    {"key": "property", "name": "Property", "description": "Lease agreements, title transfers, and property management deeds.", "template_count": 10},
]

TEMPLATES = [
    # ---------------------------------------------------------------- Corporate
    {
        "id": "nda",
        "name": "Non-Disclosure Agreement (NDA)",
        "description": "Protect confidential information and trade secrets shared between parties.",
        "category": "Corporate",
        "icon": "lock",
        "fields": [
            {"name": "disclosing_party", "label": "Disclosing Party", "type": "text", "required": True},
            {"name": "receiving_party", "label": "Receiving Party", "type": "text", "required": True},
            {"name": "effective_date", "label": "Effective Date", "type": "date", "required": True},
            {"name": "purpose", "label": "Purpose of Disclosure", "type": "textarea", "required": True},
            {"name": "confidential_information", "label": "Type of Confidential Information", "type": "textarea", "required": False},
            {"name": "term_months", "label": "Confidentiality Term (months)", "type": "number", "required": False},
            {"name": "jurisdiction", "label": "Jurisdiction", "type": "text", "required": False},
        ]
    },
    {
        "id": "partnership",
        "name": "Partnership Deed",
        "description": "Establish a partnership including profit-sharing and responsibilities.",
        "category": "Corporate",
        "icon": "handshake",
        "fields": [
            {"name": "firm_name", "label": "Firm Name", "type": "text", "required": True},
            {"name": "partners", "label": "Partners", "type": "textarea", "required": True},
            {"name": "capital", "label": "Capital Contribution", "type": "text", "required": True},
            {"name": "profit_ratio", "label": "Profit Sharing Ratio", "type": "text", "required": True},
            {"name": "place", "label": "Place of Business", "type": "text", "required": True},
            {"name": "business_nature", "label": "Nature of Business", "type": "textarea", "required": False},
            {"name": "start_date", "label": "Partnership Start Date", "type": "date", "required": False},
        ]
    },
    {
        "id": "service",
        "name": "Service Agreement",
        "description": "Define scope of work and payment terms for freelancers and vendors.",
        "category": "Corporate",
        "icon": "handshake",
        "fields": [
            {"name": "client", "label": "Client Name", "type": "text", "required": True},
            {"name": "service_provider", "label": "Service Provider Name", "type": "text", "required": True},
            {"name": "scope", "label": "Scope of Services", "type": "textarea", "required": True},
            {"name": "fee", "label": "Fee", "type": "text", "required": True},
            {"name": "start_date", "label": "Start Date", "type": "date", "required": True},
            {"name": "end_date", "label": "End Date", "type": "date", "required": False},
            {"name": "payment_terms", "label": "Payment Terms", "type": "textarea", "required": False},
            {"name": "jurisdiction", "label": "Jurisdiction", "type": "text", "required": False},
        ]
    },
    # ------------------------------------------------------------- Real Estate
    {
        "id": "lease",
        "name": "Rental / Leave & License Agreement",
        "description": "Formalize residential or commercial property rentals.",
        "category": "Real Estate",
        "icon": "home",
        "fields": [
            {"name": "landlord", "label": "Licensor Name", "type": "text", "required": True},
            {"name": "landlord_father", "label": "Licensor Father's Name", "type": "text", "required": False},
            {"name": "landlord_address", "label": "Licensor Address", "type": "textarea", "required": False},
            {"name": "landlord_pan", "label": "Licensor PAN", "type": "text", "required": False},

            {"name": "tenant", "label": "Licensee Name", "type": "text", "required": True},
            {"name": "tenant_father", "label": "Licensee Father's Name", "type": "text", "required": False},
            {"name": "tenant_address", "label": "Licensee Address", "type": "textarea", "required": False},
            {"name": "tenant_pan", "label": "Licensee PAN", "type": "text", "required": False},

            {"name": "property_address", "label": "Property Address", "type": "textarea", "required": True},
            {"name": "rent", "label": "Monthly Rent (₹)", "type": "text", "required": True},
            {"name": "deposit", "label": "Security Deposit (₹)", "type": "text", "required": True},
            {"name": "duration", "label": "Duration (Months)", "type": "text", "required": True},
            {"name": "start_date", "label": "Commencement Date", "type": "date", "required": True},

            {"name": "payment_mode", "label": "Payment Mode (UPI/Bank Transfer/Cheque)", "type": "text", "required": False},
            {"name": "notice_period", "label": "Notice Period (Months)", "type": "text", "required": False},
            {"name": "jurisdiction_city", "label": "Jurisdiction City", "type": "text", "required": False},

            {"name": "property_area", "label": "Property Area (Sq Ft)", "type": "text", "required": False},
            {"name": "property_description", "label": "Property Description", "type": "textarea", "required": False},

            {"name": "witness_1", "label": "Witness 1 Name", "type": "text", "required": False},
            {"name": "witness_2", "label": "Witness 2 Name", "type": "text", "required": False},
]
    
    },
    {
        "id": "sale_agreement",
        "name": "Sale Agreement (Immovable Property)",
        "description": "Agreement to sell immovable property — sets terms before registration.",
        "category": "Real Estate",
        "icon": "home",
        "fields": [
            {"name": "seller", "label": "Seller Name", "type": "text", "required": True},
            {"name": "buyer", "label": "Buyer Name", "type": "text", "required": True},
            {"name": "property_description", "label": "Property Description", "type": "textarea", "required": True},
            {"name": "sale_price", "label": "Sale Price", "type": "text", "required": True},
            {"name": "advance_paid", "label": "Advance Amount", "type": "text", "required": False},
            {"name": "completion_date", "label": "Registration Date", "type": "date", "required": False},
            {"name": "property_address", "label": "Property Address", "type": "textarea", "required": False},
        ]
    },
    {
        "id": "gift_deed",
        "name": "Gift Deed",
        "description": "Transfer property or assets as a gift without monetary consideration.",
        "category": "Real Estate",
        "icon": "scroll",
        "fields": [
            {"name": "donor", "label": "Donor Name & Address", "type": "textarea", "required": True},
            {"name": "donee", "label": "Donee Name & Address", "type": "textarea", "required": True},
            {"name": "property_description", "label": "Property Description", "type": "textarea", "required": True},
            {"name": "relationship", "label": "Relationship", "type": "text", "required": False},
            {"name": "date", "label": "Date", "type": "date", "required": False},
            {"name": "property_value", "label": "Approximate Value", "type": "text", "required": False},
        ]
    },
    # -------------------------------------------------------------- Employment
    {
        "id": "employment",
        "name": "Employment Agreement",
        "description": "Standardized terms for hiring full-time or part-time employees.",
        "category": "Employment",
        "icon": "badge",
        "fields": [
            {"name": "employer", "label": "Employer Name", "type": "text", "required": True},
            {"name": "employee", "label": "Employee Name", "type": "text", "required": True},
            {"name": "position", "label": "Designation", "type": "text", "required": True},
            {"name": "salary", "label": "Salary", "type": "text", "required": True},
            {"name": "start_date", "label": "Joining Date", "type": "date", "required": True},
            {"name": "notice_period", "label": "Notice Period", "type": "text", "required": False},
            {"name": "place_of_work", "label": "Place of Work", "type": "text", "required": False},
            {"name": "working_hours", "label": "Working Hours", "type": "text", "required": False},
        ]
    },
    # ---------------------------------------------------------------- Personal
    {
        "id": "affidavit",
        "name": "General Affidavit",
        "description": "Sworn written statement for declarations and verifications.",
        "category": "Personal",
        "icon": "scroll",
        "fields": [
            {"name": "deponent", "label": "Deponent Name", "type": "text", "required": True},
            {"name": "address", "label": "Address", "type": "textarea", "required": True},
            {"name": "statement", "label": "Declaration", "type": "textarea", "required": True},
            {"name": "place", "label": "Place", "type": "text", "required": False},
            {"name": "date", "label": "Date", "type": "date", "required": False},
        ]
    },
    {
        "id": "power_of_attorney",
        "name": "Power of Attorney (General)",
        "description": "Authorize another person to act on your behalf for legal or financial matters.",
        "category": "Personal",
        "icon": "badge",
        "fields": [
            {"name": "principal", "label": "Principal Details", "type": "textarea", "required": True},
            {"name": "attorney", "label": "Attorney Details", "type": "textarea", "required": True},
            {"name": "scope", "label": "Scope of Authority", "type": "textarea", "required": True},
            {"name": "date", "label": "Date", "type": "date", "required": False},
            {"name": "jurisdiction", "label": "Jurisdiction", "type": "text", "required": False},
        ]
    },
    # ----------------------------------------------------------- Legal Notices
    {
        "id": "legal_notice",
        "name": "Legal Notice",
        "description": "Formal legal notice to demand performance or remedy a legal wrong.",
        "category": "Legal Notices",
        "icon": "scroll",
        "fields": [
            {"name": "sender", "label": "Sender Details", "type": "textarea", "required": True},
            {"name": "recipient", "label": "Recipient Details", "type": "textarea", "required": True},
            {"name": "subject", "label": "Subject", "type": "text", "required": True},
            {"name": "facts", "label": "Facts", "type": "textarea", "required": True},
            {"name": "demand", "label": "Demand", "type": "textarea", "required": True},
            {"name": "compliance_days", "label": "Days to Comply", "type": "text", "required": False},
        ]
    },
    {
        "id": "consumer_complaint",
        "name": "Consumer Complaint (Deficiency in Service)",
        "description": "Complaint to Consumer Commission for deficiency in service or defective goods.",
        "category": "Legal Notices",
        "icon": "scroll",
        "fields": [
            {"name": "complainant", "label": "Complainant Details", "type": "textarea", "required": True},
            {"name": "opposite_party", "label": "Opposite Party Details", "type": "textarea", "required": True},
            {"name": "purchase_details", "label": "Purchase Details", "type": "textarea", "required": True},
            {"name": "deficiency", "label": "Deficiency / Defect", "type": "textarea", "required": True},
            {"name": "relief_sought", "label": "Relief Sought", "type": "textarea", "required": True},
            {"name": "claim_amount", "label": "Claim Amount (₹)", "type": "text", "required": False},
        ]
    },
]


def get_template(template_id: str):
    for tpl in TEMPLATES:
        if tpl["id"] == template_id:
            return tpl
    return None
