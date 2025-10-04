from odoo import models, _
from odoo.exceptions import UserError
from PyPDF2 import PdfWriter, PdfReader
import io
import base64
from datetime import datetime

from odoo import fields, models, api, _
from odoo.exceptions import UserError, ValidationError, RedirectWarning
from odoo.tools.misc import format_date

import base64
import json
import os
import re
import requests
import uuid
from cryptography.hazmat.primitives.serialization import Encoding
from tempfile import NamedTemporaryFile
from odoo.tools import zeep
from odoo.tools.zeep import Client, wsse, wsa
from odoo.tools.zeep.exceptions import Fault
from lxml import etree
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
from markupsafe import Markup
from OpenSSL import crypto
from urllib3.util.ssl_ import create_urllib3_context
from urllib3.contrib.pyopenssl import inject_into_urllib3
from urllib3.connectionpool import HTTPSConnectionPool
from requests.exceptions import SSLError


class HrPayslip(models.Model):
    _inherit = "hr.payslip"

    def action_secure_and_save(self):
        for slip in self:
            if not slip.employee_id.work_email:
                raise UserError(_("Employee email not found for password protection."))
            # Render payslip PDF
            pdf_content, _ = self.env['ir.actions.report'].with_context(
                force_report_rendering=True
            )._render_qweb_pdf(
                'hr_payroll.action_report_payslip', 
                res_ids=slip.ids
            )
            # Password = employee email
            password = slip.employee_id.work_email

            # Encrypt PDF using PyPDF2
            reader_stream = io.BytesIO(pdf_content)
            reader = PdfReader(reader_stream)
            writer = PdfWriter()
            
            # Add all pages from reader to writer
            for page in reader.pages:
                writer.add_page(page)
            
            # Encrypt with password
            writer.encrypt(password)

            # Write encrypted PDF to bytes
            encrypted_stream = io.BytesIO()
            writer.write(encrypted_stream)
            encrypted_pdf = encrypted_stream.getvalue()
            contact_id = self.employee_id.sudo()._get_related_partners()
            user_id = self.employee_id.sudo().user_id
            # if not user_id:
            #     self.env.user

            # Create or find folders - FIXED: Using documents.document with type='folder'
            # Find or create Payroll folder
            # my_drive = self.env['documents.document'].sudo().search([
            #     ('name', '=', 'My Drive'),
            #     ('type', '=', 'folder')
            # ], limit=1)
            
            # if not my_drive:
            #     my_drive = self.env['documents.document'].sudo().create({
            #         'name': 'Payroll',
            #         'type': 'folder',
            #     })
            my_drive = self.env['documents.document'].sudo().search([
                ('name', '=', 'My Drive'),
                ('type', '=', 'folder')
            ], limit=1)
            payroll_folder = self.env['documents.document'].sudo().search([
                ('name', '=', 'Payroll'),
                ('type', '=', 'folder'),
                ('folder_id', '=', my_drive.id)
            ], limit=1)
            
            if not payroll_folder:
                payroll_folder = self.env['documents.document'].sudo().create({
                    'name': 'Payroll',
                    'type': 'folder',
                    'folder_id' : my_drive.id,
                    'partner_id' : contact_id.id,
                    'owner_id': user_id.id if user_id else self.env.uid
                })

            # Find or create year-month subfolder under Payroll folder
            current_date = datetime.now()
            month_folder_name = current_date.strftime("%Y")
            month_folder = self.env['documents.document'].sudo().search([
                ('name', '=', month_folder_name),
                ('type', '=', 'folder'),
                ('folder_id', '=', payroll_folder.id),
                ('partner_id', '=', contact_id.id)
            ], limit=1)
            
            if not month_folder:
                month_folder = self.env['documents.document'].sudo().create({
                    'name': month_folder_name,
                    'type': 'folder',
                    'folder_id': payroll_folder.id,
                    'partner_id' : contact_id.id,
                    'owner_id': user_id.id if user_id else self.env.uid
                })

            # Create document record (file)
            document_name = f"Payslip_{slip.number or slip.id}_{slip.employee_id.name.replace(' ', '_')}.pdf"
            document = self.env['documents.document'].sudo().create({
                'name': document_name,
                'folder_id': month_folder.id,
                'datas': base64.b64encode(encrypted_pdf),
                'mimetype': 'application/pdf',
                'partner_id' : contact_id.id,
                'owner_id': user_id.id if user_id else self.env.uid,
                'res_model': 'hr.payslip',
                'res_id': slip.id,
                'type': 'binary',  # This indicates it's a file, not a folder
            })

            print(f"Document created: {document.name} (ID: {document.id})")
            print(f"Folder path: Payroll/{month_folder_name}")

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Success',  # Remove _() wrapper
                'message': 'Payslips have been securely saved to Documents.',  # Remove _() wrapper
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            }
        }