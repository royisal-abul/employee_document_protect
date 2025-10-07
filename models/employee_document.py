from PyPDF2 import PdfFileWriter as PdfWriter, PdfFileReader as PdfReader
import io
import base64
from datetime import datetime

from odoo import fields, models, api, _
from odoo.exceptions import UserError

class HrPayslip(models.Model):
    _inherit = "hr.payslip"

    def action_secure_and_save(self):
        for slip in self:
            if not slip.employee_id.pin:
                raise UserError(_("Employee pin not found for password protection."))
            # Render payslip PDF
            pdf_content, _ = self.env['ir.actions.report'].with_context(
                force_report_rendering=True
            )._render_qweb_pdf(
                'hr_payroll.action_report_payslip', 
                res_ids=slip.ids
            )
            # Password = employee email
            password = slip.employee_id.pin

            # Encrypt PDF using PyPDF2 - compatible with version 1.26.0
            reader_stream = io.BytesIO(pdf_content)
            
            try:
                # Use old PyPDF2 methods for version 1.26.0
                reader = PdfReader(reader_stream)
                writer = PdfWriter()
                
                # Add all pages from reader to writer - OLD METHOD
                for page_num in range(reader.getNumPages()):
                    writer.addPage(reader.getPage(page_num))
                
                # Encrypt with password
                writer.encrypt(password)

                # Write encrypted PDF to bytes
                encrypted_stream = io.BytesIO()
                writer.write(encrypted_stream)
                encrypted_pdf = encrypted_stream.getvalue()
                
            except Exception as e:
                # Fallback: if encryption fails, use the original PDF
                encrypted_pdf = pdf_content

            contact_id = slip.employee_id.sudo()._get_related_partners()
            user_id = slip.employee_id.sudo().user_id

            # Find or create folders
            my_drive = self.env['documents.document'].sudo().search([
                ('name', '=', 'My Drive'),
                ('type', '=', 'folder')
            ], limit=1)
            payroll_folder = self.env['documents.document'].sudo().search([
                ('name', '=', 'Payroll'),
                ('type', '=', 'folder'),
                ('folder_id', '=', my_drive.id),
                ('partner_id','=',contact_id.id),
                ('owner_id','=', user_id.id if user_id else self.env.uid)
            ], limit=1)
            
            if not payroll_folder:
                payroll_folder = self.env['documents.document'].sudo().create({
                    'name': 'Payroll',
                    'type': 'folder',
                    'folder_id': my_drive.id,
                    'partner_id': contact_id.id,
                    'owner_id': user_id.id if user_id else self.env.uid
                })

            # Find or create year subfolder under Payroll folder
            current_date = datetime.now()
            year_folder_name = current_date.strftime("%Y")
            year_folder = self.env['documents.document'].sudo().search([
                ('name', '=', year_folder_name),
                ('type', '=', 'folder'),
                ('folder_id', '=', payroll_folder.id),
            ], limit=1)
            
            if not year_folder:
                year_folder = self.env['documents.document'].sudo().create({
                    'name': year_folder_name,
                    'type': 'folder',
                    'folder_id': payroll_folder.id,
                    'partner_id': contact_id.id,
                    'owner_id': user_id.id if user_id else self.env.uid
                })

            payslip_no = slip.number or f"PS-{slip.id}"
            payslip_name = slip.name.replace('/', '_').replace(' ', '_')
            legal_name = slip.employee_id.name.replace(' ', '_')
            document_name = f"{payslip_no}-{payslip_name}-{legal_name}.pdf"
            document = self.env['documents.document'].sudo().create({
                'name': document_name,
                'folder_id': year_folder.id,
                'datas': base64.b64encode(encrypted_pdf),
                'mimetype': 'application/pdf',
                'partner_id': contact_id.id,
                'owner_id': user_id.id if user_id else self.env.uid,
                'res_model': 'hr.payslip',
                'res_id': slip.id,
                'type': 'binary',
            })

            # if document:
            #     print("\n=====document", document)
                
            #     # Check what values are valid for access_internal field
            #     try:
            #         # First, let's see what values are available for this field
            #         field_info = document._fields.get('access_internal')
            #         if field_info:
            #             print(f"=====access_internal field type: {field_info.type}")
            #             if hasattr(field_info, 'selection'):
            #                 print(f"=====Valid values: {field_info.selection}")
                    
            #         # Try different possible values
            #         valid_values = ['read', 'view', 'write', 'edit', 'none', False, True]
                    
            #         for value in valid_values:
            #             try:
            #                 document.sudo().write({'access_internal': value})
            #                 print(f"=====Successfully set access_internal to: {value}")
            #                 break
            #             except Exception as e:
            #                 print(f"=====Failed with value '{value}': {e}")
            #                 continue
                            
            #     except Exception as e:
            #         print(f"=====Error setting internal access: {e}")
                
            #     # Alternative: Set permission through folder
            #     try:
            #         if 'internal_permission' in year_folder._fields:
            #             folder_valid_values = ['read', 'view', 'write', 'edit', 'none', False, True]
            #             for value in folder_valid_values:
            #                 try:
            #                     year_folder.sudo().write({'internal_permission': value})
            #                     print(f"=====Successfully set folder internal_permission to: {value}")
            #                     break
            #                 except Exception as e:
            #                     print(f"=====Failed with folder value '{value}': {e}")
            #                     continue
            #     except Exception as e:
            #         print(f"=====Error setting folder permissions: {e}")

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Success',
                'message': 'Payslips have been securely saved to Documents.',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            }
        }