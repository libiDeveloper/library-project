/** טיפוסי הנתונים החוזרים מה-API. משקפים את ה-DTOs בשרת. */

import type { PendingPartner } from './chat'

export interface User {
  UserID: number
  Name: string
  Phone: string
  Email: string
  Credit?: number
}

export interface Hotel {
  HotelID: number
  Name: string
  Address: string
  Kosher: boolean
  ContactPerson: string
}

export interface Vacation {
  VacationID: number
  HotelID: number
  StartV: string
  EndV: string
  Program: string | null
  BasicCost: number
  NumberOfRooms: number
  NumberOfFloors: number
  IsPublished?: boolean
}

/** עובדת / מזכירה במערכת. */
export interface Worker {
  IDCard: number
  Name: string | null
  PhoneNumber: string | null
  Email: string | null
  Permissions: number | null
}

export type PermissionType = 'ADMIN' | 'SECRETARY' | 'GROUP_MANAGER'

export interface Permission {
  AuthorizationID: number
  AuthorizationType: PermissionType
}

export interface PublicVacation {
  VacationID: number
  StartV: string | null
  EndV: string | null
  BasicCost: number | null
  hotel_name: string | null
}

export interface MyPlacementResponse {
  room: { RoomNumber: string | null; Floor: number | null; NumberOfBeds: number | null } | null
  Price?: number | null
  message: string
  /** שמות השותפות באותו חדר. */
  roommates?: string[]
  /** בקשות שותפות שעדיין ממתינות (השותפה טרם ביקשה / טרם נרשמה). */
  partner_pending?: PendingPartner[]
}

export interface PublicVacationDetails {
  VacationID: number
  StartV: string | null
  EndV: string | null
  Program: string | null
  BasicCost: number | null
  hotel: { HotelID: number; Name: string; Address: string; Kosher: boolean } | null
}

export interface Room {
  RoomID: number
  RoomNumber: string
  Floor: number
  HotelID: number
  NumberOfBeds: number
}

export interface Preference {
  PreferencesID: number
  PreferenceType: string
}

export interface Question {
  id: string
  text: string
  type: string
  required: boolean
  only_for: string | null
}

export interface BotSession {
  SessionID: number
  UserID: number | null
  VacationID: number | null
  GroupID: number | null
  Phone: string
  Status: string
  CurrentQuestionID: string | null
}

export interface BotReply {
  message: string | null
  next_question: Question | null
  session: BotSession
  missing_required_fields?: string[]
  final_confirmation_ready?: boolean
  start_date?: string | null
  end_date?: string | null
  hotel_name?: string | null
  hotel_address?: string | null
  error?: string
}

export interface AdminUser {
  UserID: number
  Name: string
  Phone: string
  Email: string
  Credit: number
}

export interface AdminDashboard {
  admin: string
  registered_count: number
  credit_users_count: number
  credit_numbers: number[]
}

export interface Placement {
  PlacementID: number
  RoomID: number
  VacationersCustomersID: number
  Price: number | null
  /** שם הנופשת — מגיע מהשרת; ריק רק כשרשומת הלקוחה חסרה. */
  Name?: string | null
  Phone?: string | null
  RoomNumber?: string | null
  Floor?: number | null
}

export interface RoomInHotel {
  RoomID: number
  RoomNumber: string
  Floor: number
  NumberOfBeds: number
}

export interface VacationHotelResponse {
  hotel: { HotelID: number; Name: string; Address: string; Kosher: boolean }
  rooms: RoomInHotel[]
}

export interface VacationerCustomer {
  VacationIDForCustomers: number
  UserID: number
  VacationID: number
  UpdateDate: string
  GroupMemberNumber: number | null
}

export interface AssignmentReport {
  total_users: number
  assigned_users: number
  unassigned_users: number
}

export type UnassignedReason = 'capacity' | 'protected' | 'partner_unavailable' | 'unknown'

/** משתמשת שלא שובצה, עם הסבר שהמנוע בדק במודל עצמו. */
export interface UnassignedRow {
  UserID: number
  Name: string | null
  Phone: string | null
  reason: UnassignedReason
  total_users: number
  total_beds: number
  partner_names: string[]
}

/** שותפות שבוטלה לפני ההרצה — לא נמצא להן שיבוץ שבו שתיהן יחד. */
export interface CanceledPartner {
  UserID: number
  PartnerUserID: number
  UserName: string | null
  PartnerName: string | null
}

/** פלט ייצוא האקסל: נתיבי הקבצים, והטבלאות עצמן לכל דוח. */
export interface ExcelExport {
  paths: Record<string, string>
  tables?: Record<string, unknown[]>
}

export interface AssignmentRunResult {
  placements: Placement[]
  report: AssignmentReport
  excel_export: ExcelExport | Record<string, string> | null
  unassigned?: UnassignedRow[]
  canceled_partners?: CanceledPartner[]
}

export interface AssignmentResponse {
  placements: Placement[]
}

export interface MyPlacement {
  room: { RoomNumber: string | null; Floor: number | null; NumberOfBeds: number | null } | null
  Price?: number | null
  message: string
}
