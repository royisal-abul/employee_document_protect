from odoo import models, fields

class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    payslip_password_rule = fields.Selection([
        ('emp_id', "Employee ID"),
        ('email', "Work Email"),
        ('dob', "Date of Birth (YYYYMMDD)"),
        ('custom', "Custom Rule"),
    ], string="Payslip Password Rule", default='emp_id',
       config_parameter="employee_document_protect.payslip_password_rule")
